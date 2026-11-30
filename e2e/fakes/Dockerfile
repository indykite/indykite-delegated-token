# Fakes of the e2e rig: the mock identity provider and platform stub ('fakes.py'), and the echo targets ('echo.py').
# The default command runs the fakes; 'python echo.py <mcp|a2a>' runs an echo target.
# Images are pinned by digest, Renovate keeps them up to date.
FROM python:3.13-slim-trixie@sha256:e48f59cdba69a3cbd9ed2cf0f348d90d45a8d350d98134cf1070bc106ee9ed90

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
