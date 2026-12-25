ARG BASE_IMAGE=dhi.io/python:3.14-debian13

# The hardened runtime image has no shell or package manager: everything is prepared here.
FROM ${BASE_IMAGE}-dev AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache
COPY LICENSE manage.py ./
COPY ciponius ./ciponius
RUN .venv/bin/python -m compileall -q ciponius \
    && DATA_DIR=/data .venv/bin/python manage.py update_data

FROM ${BASE_IMAGE}
WORKDIR /app
COPY --from=build /app /app
# Writable by the runtime user, to refresh the data without rebuilding the image.
COPY --from=build --chown=65532:65532 /data /data
ENV PATH=/app/.venv/bin:/usr/local/bin:/usr/bin:/bin DATA_DIR=/data PYTHONUNBUFFERED=1
USER 65532
EXPOSE 8000
# The static file is served whatever the value of ALLOWED_HOSTS.
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/static/favicon.svg', timeout=4)"]
# A single process, because each one keeps the data in memory (about 250 MB).
# At most 8 threads are used by downloads (views.py), the others remain available for the pages.
CMD ["gunicorn", "ciponius.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "16", "--worker-tmp-dir", "/dev/shm", "--no-control-socket"]

# At the end, so that a new date or commit does not invalidate the previous layers.
ARG BASE_IMAGE
ARG VERSION=dev
ARG REVISION=unknown
ARG CREATED=1970-01-01T00:00:00Z
LABEL org.opencontainers.image.title="Ciponius" \
      org.opencontainers.image.description="Public information about IP addresses and domain names" \
      org.opencontainers.image.authors="d9pouces" \
      org.opencontainers.image.vendor="d9pouces" \
      org.opencontainers.image.url="https://github.com/d9pouces/Ciponius" \
      org.opencontainers.image.source="https://github.com/d9pouces/Ciponius" \
      org.opencontainers.image.documentation="https://github.com/d9pouces/Ciponius#readme" \
      org.opencontainers.image.licenses="CECILL-B" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      org.opencontainers.image.created="${CREATED}" \
      org.opencontainers.image.base.name="${BASE_IMAGE}"
