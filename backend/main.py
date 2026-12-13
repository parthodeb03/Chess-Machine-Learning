from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from threading import Thread

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api import ai, analytics, auth, games, learning, levels
from backend.core.config import ROOT_DIR, settings
from backend.machine_learning.policy import policy_service
from backend.patterns.adapter import stockfish
from backend.seed import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_database()
    if settings.warm_models:
        Thread(target=policy_service.warm_up, name="policy-warmup", daemon=True).start()
    yield
    stockfish.close()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "Adaptive chess platform with python-chess rules, alpha-beta search, "
        "dataset-trained move policies, and engine-assisted move analysis."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(games.router)
app.include_router(ai.router)
app.include_router(levels.router)
app.include_router(learning.router)
app.include_router(analytics.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "stockfish_available": stockfish.available,
        "database": settings.database_url.split("://", 1)[0],
    }


frontend = Path(ROOT_DIR) / "frontend"
if frontend.exists():

    @app.get("/", include_in_schema=False)
    def splash():
        return FileResponse(
            frontend / "splash.html",
            headers={"Cache-Control": "no-store, must-revalidate"},
        )

    app.mount("/", StaticFiles(directory=str(frontend), html=True), name="frontend")
