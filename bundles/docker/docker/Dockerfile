# Copyright (c) 2025 Jebel Quant Research
# SPDX-License-Identifier: MIT
#
# ================================
# Build Arguments
# ================================
# Python version from .python-version (single source of truth)
# MUST be passed via --build-arg PYTHON_VERSION=$(cat .python-version)
# Docker cannot read files before FROM, so the build process must pass this.
# Use: make docker-build (reads .python-version automatically)
#
# Every image below is pinned by digest, and none of them carries Python. A digest wins over
# the tag beside it, so `python:${PYTHON_VERSION}-slim@sha256:...` would build one fixed Python
# whatever PYTHON_VERSION says. uv installs the interpreter instead, checking the download
# against the sha256 it ships for it.
ARG PYTHON_VERSION=3.12

# The uv binary and nothing else. Renovate's `uv` manager moves the tag and digest together.
FROM astral/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

# ================================
# Stage 1: Builder
# ================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS builder
ARG PYTHON_VERSION

COPY --from=uv /uv /usr/local/bin/uv

# The interpreter lives outside /app, at the same path in both stages, because the virtual
# environment links to it by absolute path.
ENV UV_PYTHON_INSTALL_DIR=/opt/python \
    UV_PYTHON_PREFERENCE=only-managed

WORKDIR /app

# A dependency declared as a Git source in `[tool.uv.sources]` is fetched by shelling out
# to git, and the slim base image ships none -- so without this, `uv sync` fails on such a
# project with `git: command not found` before any credential is even consulted. Builder
# stage only; the runtime stage below never sees it.
RUN apt-get update && \
    apt-get install -y --no-install-recommends ca-certificates=20* git=1:2.47.* && \
    rm -rf /var/lib/apt/lists/*

# pip and ensurepip are dropped: uv does the installing, the runtime image never does, and
# an unused pip is only something for a vulnerability scanner to report.
RUN uv python install --no-bin "${PYTHON_VERSION}" && \
    rm -rf /opt/python/*/lib/python3.*/site-packages/pip \
           /opt/python/*/lib/python3.*/site-packages/pip-*.dist-info \
           /opt/python/*/lib/python3.*/ensurepip \
           /opt/python/*/bin/pip*

# Create non-root user. The UID is numeric and explicit because a name only exists inside
# the image: hadolint's DL3066 -- reported by rhiza_docker.yml's lint step -- asks for a
# number, and Kubernetes' runAsNonRoot refuses to admit a pod whose image names a
# non-numeric user because the kubelet cannot verify it is not root.
RUN useradd -m -u 10001 app_user && chown app_user:app_user /app

# Use non-root user
USER 10001

# Copy the manifest, then the source tree if there is one. Two instructions rather than
# one, because docker copies a directory's *contents* and not the directory: with `src*`
# among several sources and `./` as the destination, `src/pkg/` landed at `/app/pkg/` and
# every src-layout build backend then failed with `Expected a Python module at
# src/pkg/__init__.py`. A trailing `./src/` puts the contents back where the manifest says
# they are, and a `src*` that matches nothing is still not an error, which is what keeps a
# project without one building.
COPY --chown=app_user:app_user pyproject.toml uv.lock README.md ./
COPY --chown=app_user:app_user src* ./src/

# Install dependencies into .venv (no dev deps).
#
# Private dependencies: `rhiza_docker.yml` passes GH_PAT and UV_EXTRA_INDEX_URL as BuildKit
# *secrets* (`--secret id=gh_pat,env=GH_PAT`), which exist only for this instruction and land
# in no layer -- a `--build-arg` would be baked into the image and readable with
# `docker history` (#1691). The mounts carry the build user's uid because BuildKit mounts a
# secret root-owned and mode 0400 by default, which `USER 10001` cannot read. Git is
# configured through its GIT_CONFIG_* environment rather than a file, so there is nothing to
# scrub afterwards. An absent secret is an empty (or missing) file: neither branch fires and
# the build behaves exactly as it did before, which is what a project with no private
# dependencies needs -- and what a fork PR gets, since forks receive no secrets.
RUN --mount=type=secret,id=gh_pat,uid=10001 \
    --mount=type=secret,id=uv_extra_index_url,uid=10001 \
    if [ -s /run/secrets/gh_pat ]; then \
      GIT_CONFIG_KEY_0="url.https://$(cat /run/secrets/gh_pat)@github.com/.insteadOf"; \
      export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0="https://github.com/"; \
    fi && \
    if [ -s /run/secrets/uv_extra_index_url ]; then \
      UV_EXTRA_INDEX_URL="$(cat /run/secrets/uv_extra_index_url)"; \
      export UV_EXTRA_INDEX_URL; \
    fi && \
    uv sync --python "${PYTHON_VERSION}" --frozen --no-dev --no-cache && \
    # Install the package itself (non-editable, so src/ is not required afterwards) \
    uv pip install --no-deps .

# Remove source and caches to shrink the image. The packages' *.dist-info stays: Trivy finds
# installed Python packages by it, and importlib.metadata reads versions and entry points from
# it. `-prune` stops find descending into a folder it has just deleted, which it would report
# as an error; nothing here may be excused with `|| true`, which hides every failure before it.
RUN rm -rf ./src/ ~/.cache/ && \
    rm -rf /app/.venv/CACHEDIR.TAG && \
    rm -rf /app/.venv/bin/activate* && \
    rm -rf /app/.venv/bin/deactivate.bat && \
    rm -rf /app/.venv/bin/pydoc.bat && \
    rm -rf /app/.venv/.gitignore /app/.venv/.lock && \
    find /app/.venv -name "_virtualenv.*" -delete && \
    find /app/.venv -name "__pycache__" -type d -prune -exec rm -rf {} + && \
    find /app/.venv -name "*.pyc" -delete


# ================================
# Stage 2: Runtime
# ================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime

WORKDIR /app

# Install small system tools, the CA certificates and time zones Python programs expect, and update packages to fix security vulnerabilities
# Fixes CVE-2025-38248, CVE-2025-40170, CVE-2025-68800, CVE-2025-68811, CVE-2025-71085
# CVE-2025-71116, CVE-2026-22984, CVE-2026-22990, CVE-2026-23001, CVE-2026-23010
# CVE-2026-23050, CVE-2026-23054, CVE-2026-23074, CVE-2026-23084, CVE-2026-23097
RUN apt-get update && \
    apt-get install -y --no-install-recommends ca-certificates=20* netbase=6.* tzdata=20* nano=8.* tree=2.* && \
    apt-get upgrade -y linux-libc-dev && \
    rm -rf /var/lib/apt/lists/*

# Create non-root user, with the same numeric UID as the builder stage so the files copied
# from it keep their owner.
RUN useradd -m -u 10001 app_user && chown app_user:app_user /app

# Copy the interpreter, then the stripped .venv that links to it
COPY --from=builder /opt/python /opt/python
COPY --from=builder --chown=app_user:app_user /app/.venv /app/.venv

# Set virtual environment PATH
ENV PATH="/app/.venv/bin:$PATH"
ENV LANG=C.UTF-8
ENV PYTHONDONTWRITEBYTECODE=1

# Switch to non-root
USER 10001

# Default application start command (replace module/script as appropriate)
CMD ["python", "-m", "src"]

