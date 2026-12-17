from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.designs import router as designs_router
from app.api.libraries import router as libraries_router
from app.config import get_settings
from app.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "VoltForge — AI-Assisted Generative Engineering Platform for Low-Voltage "
            "Three-Phase DOL Motor-Starter Panel Design. "
            "AI interprets; deterministic engines calculate; verified rules evaluate."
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

    app.include_router(libraries_router)
    app.include_router(designs_router)
    return app


app = create_app()
