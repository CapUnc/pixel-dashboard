# The display service for the Synology NAS (Container Manager). See docs/nas-setup.md.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

# The pixoo library imports Tk even when it drives the real device, so the Tk runtime has to be there.
# Fonts aren't needed; OpenCV (photos) is the headless build.
RUN apt-get update && apt-get install -y --no-install-recommends tk libglib2.0-0 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy TZ=America/Chicago PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
COPY pixel ./pixel
COPY console ./console
COPY assets/style-refs ./assets/style-refs
COPY assets/fonts ./assets/fonts

EXPOSE 8064
CMD ["uv", "run", "--no-sync", "python", "-m", "pixel"]
