FROM python:3.12-slim

RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock

COPY humanizer_mcp/ ./humanizer_mcp/
COPY data/ ./data-defaults/
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh

# Pre-create /app/data with the runtime user's ownership so that when
# Docker mounts a fresh named volume at this path, the volume-populate
# step carries over the directory's UID/GID/mode. Without this line,
# a fresh volume's root dir is owned root:root mode 755 and the non-root
# container user (app, uid 10001) cannot write to it, so the entrypoint's
# first-run clone fails with "Permission denied" and the container goes
# into a restart loop.
RUN useradd --system --uid 10001 --home-dir /tmp --shell /usr/sbin/nologin app \
    && mkdir -p /app/data && chown app /app/data

# CRITICAL: Set PYTHONPATH so 'from humanizer_mcp.xxx import yyy' resolves
# correctly. The package is not pip-installed in the image; the entrypoint runs
# `python -m humanizer_mcp.server`, which needs /app on the path.
ENV PYTHONPATH=/app
# The synced volume is the data source in the container; name it explicitly so
# no other data directory (such as package data) can take precedence.
ENV HUMANIZER_DATA_DIR=/app/data
ENV GIT_AUTHOR_NAME=mcp-humanizer
ENV GIT_AUTHOR_EMAIL=mcp-humanizer@human.local

USER app

EXPOSE 8016

ENTRYPOINT ["./entrypoint.sh"]
