"""FastAPI entrypoint. Serves the API and the built React SPA from one
container / one URL so hosting later is a single deploy behind one subdomain."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .db import close_pool, get_pool
from .routes.api import router as api_router

# backend/app/main.py -> repo root is two parents up from app/
_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()  # warm the pool; fail fast if DB is unreachable
    yield
    await close_pool()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="NanoHab Rounds", version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in s.cors_origins.split(",")],
        allow_methods=["*"], allow_headers=["*"], allow_credentials=False,
    )

    app.include_router(api_router)

    # Serve the built SPA if present (production / single-container mode).
    if _FRONTEND_DIST.is_dir():
        assets = _FRONTEND_DIST / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/")
        async def _index():
            return FileResponse(_FRONTEND_DIST / "index.html")

        @app.get("/{path:path}")
        async def _spa(path: str):
            candidate = _FRONTEND_DIST / path
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(_FRONTEND_DIST / "index.html")  # client-side routing

    return app


app = create_app()
