#!/usr/bin/env python3
"""Erzeugt sbom/firefly-arc.cdx.json (CycloneDX 1.6) aus den Container-Images von firefly-ARC.

Braucht nur Python und Syft (https://github.com/anchore/syft) im PATH, kein Docker (aber eine Anmeldung an dhi.io: syft login dhi.io):

    python sbom/generate.py

Die Image-Liste kommt aus docker-compose.yml (Ollama im Cluster aus values.yaml), die Tags der eigenen Images aus
charts/firefly-arc/values-prod.yaml. Gescannt wird linux/amd64.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "sbom" / "firefly-arc.cdx.json"
MODEL_FILE = ROOT / "sbom" / "ollama-model.json"
OWN_REPOSITORY = "schiggyldk/firefly-arc"
OWN_SERVICES = ("frontend", "profile-service", "text-extractor")
REPO_URL = "https://github.com/LilianDK/firefly-ARC"
# Langfuse veröffentlicht seine Images auch auf Docker Hub; von dort wird gescannt
MIRRORS = {"docker.langfuse.com/": ""}
# Aus den Syft-Angaben reicht das hier, um ein Paket im Image wiederzufinden
KEEP_PROPERTIES = {"syft:package:type", "syft:location:0:path"}


def compose_images():
    """{Image: optional?} aus docker-compose.yml, ohne die eigenen Images."""
    images = {}
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    for block in re.split(r"\n(?=  [\w-]+:\n)", text):
        match = re.search(r"^    image: (\S+)", block, re.M)
        if not match:
            continue
        image = re.sub(r"\$\{\w+:-([^}]*)\}", r"\1", match[1])
        if not image.startswith(OWN_REPOSITORY + ":"):
            optional = bool(re.search(r"^    profiles:", block, re.M))
            images[image] = images.get(image, True) and optional
    return images


def cluster_images():
    """Ollama im Cluster: anderes Image als lokal in docker-compose.yml."""
    values = (ROOT / "charts/firefly-arc/values.yaml").read_text(encoding="utf-8")
    match = re.search(r"^ollama:\n.*?^    repository: (\S+)\n    tag: (\S+)$", values, re.M | re.S)
    if not match:
        sys.exit("Kein Ollama-Image in values.yaml gefunden")
    return {f"{match[1]}:{match[2]}": False}


def own_images():
    values = (ROOT / "charts/firefly-arc/values-prod.yaml").read_text(encoding="utf-8")
    images = {}
    for service in OWN_SERVICES:
        tag = re.search(rf"^  tag: ({service}-sha-\w+)$", values, re.M)
        if not tag:
            sys.exit(f"Kein Tag für {service} in values-prod.yaml gefunden")
        images[f"{OWN_REPOSITORY}:{tag[1]}"] = False
    return images


def pull_reference(image):
    for prefix, replacement in MIRRORS.items():
        if image.startswith(prefix):
            return replacement + image[len(prefix):]
    return image


def scan(image):
    """Scannt ein Image und gibt (CycloneDX-Dokument, Syft-Metadaten des Images) zurück."""
    with tempfile.TemporaryDirectory() as tmp:
        cdx, native = Path(tmp, "cdx.json"), Path(tmp, "syft.json")
        result = subprocess.run(
            ["syft", "scan", f"registry:{pull_reference(image)}", "--platform", "linux/amd64", "-q",
             "-o", f"cyclonedx-json@1.6={cdx}", "-o", f"syft-json={native}"],
            capture_output=True, text=True,
            env={**os.environ, "SYFT_CHECK_FOR_APP_UPDATE": "false"},
        )
        if result.returncode:
            raise RuntimeError(f"{image}: {result.stderr.strip()}")
        print(f"gescannt: {image}", file=sys.stderr)
        return json.loads(cdx.read_bytes()), json.loads(native.read_bytes())["source"]["metadata"]


def docker_hub_digest(image):
    repository, tag = image.split(":")
    token_url = f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repository}:pull"
    with urllib.request.urlopen(token_url, timeout=30) as response:
        token = json.load(response)["token"]
    request = urllib.request.Request(
        f"https://registry-1.docker.io/v2/{repository}/manifests/{tag}", method="HEAD",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.oci.image.index.v1+json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.headers["docker-content-digest"]


def container(image, digest=None, labels=None, optional=False):
    name, _, tag = image.rpartition(":")
    if not name:  # Image ohne Tag
        name, tag = image, "latest"
    component = {
        "bom-ref": f"image:{image}",
        "type": "container",
        "name": name,
        "version": (labels or {}).get("org.opencontainers.image.version", tag)
        if name.startswith("docker.langfuse.com/") else tag,
        "scope": "optional" if optional else "required",
    }
    if digest:
        # Digest der Image-Übersicht (alle Architekturen), so auch mit docker pull name@digest nutzbar
        repository = pull_reference(image).partition(":")[0]
        if "/" not in repository:  # offizielle Docker-Hub-Images
            repository = f"library/{repository}"
        if "." not in repository.partition("/")[0]:  # keine Registry genannt
            repository = f"docker.io/{repository}"
        component["purl"] = f"pkg:oci/{name.split('/')[-1]}@{digest.replace(':', '%3A')}" \
                            f"?repository_url={repository}&tag={tag}"
        component["properties"] = [{"name": "firefly-arc:image:digest", "value": digest}]
    if name == OWN_REPOSITORY:
        component["licenses"] = [{"license": {"id": "MIT"}}]
    elif (labels or {}).get("org.opencontainers.image.licenses"):
        component["licenses"] = [{"expression": labels["org.opencontainers.image.licenses"]}]
    return component


def add_packages(bom, image, scanned):
    """Übernimmt die Pakete eines Images; bom-refs bekommen das Image als Präfix."""
    parent = f"image:{image}"
    refs = {}
    for component in scanned["components"]:
        if component["type"] == "file":
            continue
        refs[component["bom-ref"]] = component["bom-ref"] = f"{image}|{component['bom-ref']}"
        kept = [p for p in component.get("properties", []) if p["name"] in KEEP_PROPERTIES]
        component["properties"] = kept + [{"name": "firefly-arc:image", "value": image}]
        bom["components"].append(component)
    edges = {ref: set() for ref in refs.values()}
    for dependency in scanned.get("dependencies", []):
        if dependency["ref"] in refs:
            edges[refs[dependency["ref"]]] |= {refs[r] for r in dependency.get("dependsOn", []) if r in refs}
    bom["dependencies"] += [{"ref": ref, "dependsOn": sorted(to)} for ref, to in edges.items()]
    return sorted(refs.values()), parent


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skip", action="append", default=[], metavar="IMAGE",
                        help="Image nur nennen, nicht scannen (z. B. Registry nicht erreichbar)")
    args = parser.parse_args()

    images = {**own_images(), **compose_images(), **cluster_images()}
    if unknown := set(args.skip) - set(images):
        sys.exit(f"Unbekannt bei --skip: {', '.join(unknown)}")
    model = json.loads(MODEL_FILE.read_text(encoding="utf-8"))
    if docker_hub_digest(model["image"]) != model["digest"]:
        sys.exit(f"{model['image']} wurde neu gebaut: {MODEL_FILE.name} prüfen und digest anpassen")

    to_scan = [i for i in images if i not in args.skip] + [model["base"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        scans = dict(zip(to_scan, pool.map(scan, to_scan)))

    revision = next(iter(images)).rpartition("-")[2]
    root_ref = "firefly-arc"
    bom = {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tools": scans[model["base"]][0]["metadata"]["tools"],
            "component": {
                "bom-ref": root_ref,
                "type": "application",
                "name": "firefly-ARC",
                "version": f"sha-{revision}",
                "licenses": [{"license": {"id": "MIT"}}],
                "externalReferences": [{"type": "vcs", "url": REPO_URL}],
            },
        },
        "components": [],
        "dependencies": [],
    }

    top_level = []
    for image, optional in images.items():
        if image in args.skip:
            bom["components"].append(container(image, optional=optional))
            packages, parent = [], f"image:{image}"
        else:
            scanned, meta = scans[image]
            digest = meta["repoDigests"][0].partition("@")[2]
            bom["components"].append(container(image, digest, meta.get("labels"), optional))
            packages, parent = add_packages(bom, image, scanned)
        bom["dependencies"].append({"ref": parent, "dependsOn": packages})
        top_level.append(parent)

    # Modell-Image: mehrere GB, deshalb nicht gescannt. Inhalt = Basis-Image + Modelldatei.
    bom["components"].append(container(model["image"], model["digest"]))
    packages, parent = add_packages(bom, model["image"], scans[model["base"]][0])
    model_ref = f"{model['image']}|model"
    bom["components"].append({"bom-ref": model_ref, **model["component"],
                              "properties": [{"name": "firefly-arc:image", "value": model["image"]}]})
    bom["dependencies"] += [{"ref": parent, "dependsOn": packages + [model_ref]}, {"ref": model_ref, "dependsOn": []}]
    top_level.append(parent)

    bom["dependencies"].insert(0, {"ref": root_ref, "dependsOn": top_level})
    if args.skip:
        bom["compositions"] = [{"aggregate": "incomplete", "assemblies": [f"image:{i}" for i in args.skip]}]

    OUTPUT.write_text(json.dumps(bom, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{OUTPUT.relative_to(ROOT)}: {len(top_level)} Images, {len(bom['components'])} Komponenten")


if __name__ == "__main__":
    main()
