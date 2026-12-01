import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_consultations import router as consultations_router
from app.api.routes_dashboard import router as dashboard_router
from app.api.routes_demo import router as demo_router
from app.api.routes_system import router as system_router
from app.config import settings
from app.database import Base, engine
from app.models import clinical as _models  # noqa: F401
from app.services.llm_provider import redact_secrets, validate_llm_configuration
from app.services.stt_service import get_stt_status

logger = logging.getLogger("vaaniveda.startup")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    settings.audio_dir_path.mkdir(parents=True, exist_ok=True)

    # Validate provider & API key availability at startup (never log raw secrets)
    llm_val = validate_llm_configuration()
    if llm_val.is_valid:
        logger.info(
            "LLM provider ready: active=%s (configured=%s)",
            llm_val.active_provider,
            llm_val.configured_provider,
        )
    else:
        logger.warning(
            "LLM configuration warning: %s",
            redact_secrets(llm_val.message or "Invalid LLM configuration."),
        )

    stt_active, stt_avail, stt_msg = get_stt_status()
    if stt_avail:
        logger.info("STT provider ready: active=%s", stt_active)
    else:
        logger.warning("STT unavailable at startup: %s", redact_secrets(stt_msg or ""))

    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Ambient Clinical Scribe for Hinglish & Regional Indian OPD Consultations",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system_router)
app.include_router(dashboard_router)
app.include_router(demo_router)
app.include_router(consultations_router)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.app_name}
