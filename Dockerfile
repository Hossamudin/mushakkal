# Mushakkal by Hossamudin Hassan. DEVICE is "cpu" (default) or "cuda" (NVIDIA).
FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.10.12 /uv /usr/local/bin/uv

ARG DEVICE=cpu
WORKDIR /mushakkal
ENV UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never UV_HTTP_TIMEOUT=60 UV_HTTP_RETRIES=10 UV_CONCURRENT_DOWNLOADS=4

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --extra "$DEVICE"
COPY . .

# an ordinary user, and volumes that keep the models and the history between updates
RUN useradd --create-home app && mkdir /models /data /recordings && chown app /models /data
USER app
VOLUME ["/models", "/data"]

# 0.0.0.0 is inside the container only: compose.yml publishes the port to this computer alone
ENV MUSHAKKAL_HOST=0.0.0.0 MUSHAKKAL_MODELS=/models MUSHAKKAL_DATA=/data PYTHONUNBUFFERED=1
EXPOSE 8799
HEALTHCHECK --start-period=30m CMD [".venv/bin/python", "-c", "import json,urllib.request as u; raise SystemExit(json.load(u.urlopen('http://127.0.0.1:8799/api/health'))['phase'] != 'ready')"]
CMD [".venv/bin/python", "app/server.py", "--no-browser"]
