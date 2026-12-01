from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import errors
from .config import get_settings
from .ml import registry
from .routers import admin, assess, attempts, auth, phrases, users

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if get_settings().load_models_on_startup:
        registry.load()  # models are loaded into memory once
    yield


def create_app() -> FastAPI:
    s = get_settings()
    if s.environment == "prod" and (s.jwt_secret == "change-me" or len(s.jwt_secret) < 32):
        raise RuntimeError("JWT_SECRET must be set to a random string of at least 32 characters in prod")
    app = FastAPI(title=s.app_name, version="0.1.0", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None,
                  description="Оценка произношения и проверка грамматики для изучающих кыргызский язык.")
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_list, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    errors.install(app)
    for r in (auth.router, users.router, phrases.router, assess.router, attempts.router, admin.router):
        app.include_router(r, prefix="/api/v1")

    @app.get("/api/health", tags=["health"])
    def health():
        return {"status": "ok", "models": registry.status()}

    return app


app = create_app()
