from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.schemas.clinical import SystemStatusOut
from app.services.audio_service import ALLOWED_EXTENSIONS
from app.services.llm_provider import validate_llm_configuration
from app.services.stt_service import get_stt_status

router = APIRouter(prefix="/api/system", tags=["system"])

SAFETY_DISCLAIMER = (
    "CLINICAL SAFETY NOTICE: VaaniVeda is an AI-assisted clinical documentation scribe, "
    "not an autonomous diagnostic or prescribing system. All generated SOAP notes, extracted entities, "
    "and patient summaries require review, verification, and explicit approval by a qualified doctor."
)


@router.get("/status", response_model=SystemStatusOut)
def get_system_status(db: Session = Depends(get_db)):
    stt_active, stt_avail, stt_msg = get_stt_status()
    llm_val = validate_llm_configuration()

    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return SystemStatusOut(
        app_name=settings.app_name,
        stt_configured_provider=settings.stt_provider,
        stt_active_provider=stt_active,
        stt_available=stt_avail,
        stt_setup_message=stt_msg,
        llm_configured_provider=llm_val.configured_provider,
        llm_active_provider=llm_val.active_provider,
        llm_config_valid=llm_val.is_valid,
        llm_external_configured=llm_val.external_configured,
        llm_providers_available=llm_val.available_providers,
        llm_setup_message=llm_val.message,
        database_connected=db_ok,
        supported_audio_formats=sorted(ALLOWED_EXTENSIONS),
        max_audio_size_mb=settings.max_audio_size_mb,
        supported_languages=["hinglish", "tamil_english", "english"],
        safety_disclaimer=SAFETY_DISCLAIMER,
    )


@router.get("/evaluate")
def run_system_evaluation():
    from evaluation.evaluate_pipeline import run_evaluation

    return run_evaluation()

