"""App factory. Kept the lifespan hook thin on purpose - startup should stay fast."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import api_router
from app.config import get_settings
from app.logging_config import configure_logging, get_logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = get_logger("app.startup")
    settings.ensure_data_dir()
    logger.info(
        "Starting %s v%s (env=%s, embeddings=%s, llm=%s, gemini=%s)",
        settings.app_name,
        __version__,
        settings.environment,
        settings.embedding_provider,
        settings.llm_provider,
        settings.gemini_enabled,
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Scrape YouTube transcripts and query them with Retrieval-Augmented "
            "Generation."
        ),
        lifespan=lifespan,
    )

    # TODO: tighten allow_methods/allow_headers once the frontend API surface
    # settles down, wildcard is fine for now while things are still moving
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api")

    @app.get("/", tags=["root"])
    def root() -> dict:
        return {
            "app": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
