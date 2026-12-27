from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.endpoints.ingestion import router as ingestion_router
from app.api.v1.endpoints.semantic import cluster_router, router as semantic_router
from app.api.v1.endpoints.risks import router as risk_router
from app.api.v1.endpoints.root_cause import router as root_cause_router
from app.api.v1.endpoints.capa import router as capa_router
from app.api.v1.endpoints.analytics import router as analytics_router
from app.api.v1.endpoints.records import router as records_router
from app.core.config import get_settings


settings = get_settings()

app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION)
app.include_router(ingestion_router, prefix=settings.API_V1_PREFIX)
app.include_router(semantic_router, prefix=settings.API_V1_PREFIX)
app.include_router(cluster_router, prefix=settings.API_V1_PREFIX)
app.include_router(risk_router, prefix=settings.API_V1_PREFIX)
app.include_router(root_cause_router, prefix=settings.API_V1_PREFIX)
app.include_router(capa_router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics_router, prefix=settings.API_V1_PREFIX)
app.include_router(records_router, prefix=settings.API_V1_PREFIX)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(f"{settings.API_V1_PREFIX}/health")
async def health() -> dict[str, str]:
    return {
        "name": settings.APP_NAME,
        "status": "healthy",
        "version": settings.APP_VERSION,
    }
