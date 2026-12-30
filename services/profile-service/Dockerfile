# Docker Hardened Images (kostenlos, einmal anmelden): docker login dhi.io
FROM dhi.io/uv:0-debian13 AS uv

# Build-Stufe: mit Shell, läuft als root
FROM dhi.io/python:3.13-debian13-dev AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never
COPY --from=uv /usr/local/bin/uv /usr/local/bin/uv
WORKDIR /service
COPY requirements.txt .
RUN uv venv --python /usr/bin/python3.13 .venv && uv pip install -r requirements.txt

# Laufzeit-Stufe: ohne Shell und Paketmanager, läuft als Nutzer nonroot (65532)
FROM dhi.io/python:3.13-debian13
WORKDIR /service
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH=/service/.venv/bin:$PATH
COPY --from=build /service/.venv ./.venv
COPY app ./app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
