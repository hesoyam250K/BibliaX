from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.ai_routes import router as ai_router
from app.api.analytics_routes import router as analytics_router
from app.api.routes import router as v1_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="BibliaX API",
        version="0.1.0",
        description="Biblical research and computational text analysis API",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    app.include_router(v1_router)
    app.include_router(analytics_router)
    app.include_router(ai_router)
    return app


app = create_app()
