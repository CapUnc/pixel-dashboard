# Pixel Dashboard

Living-room 64×64 Pixoo display. The spec is the source of truth.

```bash
uv run python -m pixel     # simulator window + console at http://localhost:8064
uv run python check.py     # self-check
```

- Real device: set `PIXOO_IP` (in `.env` or Container Manager). Nothing else changes.
- Secrets and settings: `.env` (see `.env.example`). Runtime settings and logs live in `data/`.
- Art goes in `assets/approved/` (from the phase 4 asset factory). Until then, slides show text fallbacks.

How it all runs, and how to change it (for people and AI sessions alike): `CLAUDE.md`.
