FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /workspace

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/workspace/.venv/bin:$PATH"

RUN apt-get update \
    && apt-get install -y --no-install-recommends binutils curl git \
    && rm -rf /var/lib/apt/lists/*

# ホストに uv は不要。依存解決はイメージ内の uv のみで行う。
# uv.lock は Dev Container 初回の postCreate で生成し、必要ならコミットする。
COPY pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --all-groups --no-install-project
