# Image mit fertig geladenem Ollama-Modell für Cluster ohne Internet.
# Wird auf GitHub (mit Internet) gebaut und in die Registry geschoben; im Cluster kopiert
# ein Init-Container /models ins Ollama-Volume (Helm: ollama.modelImage).
#
#   docker build --build-arg MODEL=qwen2.5:7b -t <registry>/firefly-arc:ollama-model-qwen2.5-7b ollama-model

ARG OLLAMA_VERSION=0.6.8

# Download nur auf der Build-Maschine, die Modelldateien sind für alle Architekturen gleich
FROM --platform=$BUILDPLATFORM ollama/ollama:${OLLAMA_VERSION} AS pull
ARG MODEL=qwen2.5:7b
ENV OLLAMA_MODELS=/models
RUN ollama serve >/tmp/ollama.log 2>&1 & \
    until ollama list >/dev/null 2>&1; do sleep 1; done; \
    ollama pull "$MODEL" && ollama list

FROM busybox:1.37
COPY --from=pull /models /models
