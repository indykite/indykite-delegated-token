# Fakes of the e2e rig: the mock identity provider and platform stub ('fakes.py'), and the echo targets ('echo.py').
# The default command runs the fakes; 'python echo.py <mcp|a2a>' runs an echo target.
# Images are pinned by digest, Renovate keeps them up to date.
FROM python:3.15-slim-trixie@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY fakes.py echo.py ./

USER 65532:65532
ENV PORT=8080 PYTHONUNBUFFERED=1
EXPOSE 8080
HEALTHCHECK --interval=2s --timeout=2s --retries=15 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz')"]
CMD ["python", "fakes.py"]
