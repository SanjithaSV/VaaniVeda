from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.api.serializers import serialize_consultation_summary
from app.database import get_db
from app.models.clinical import Consultation, SOAPNote, SOAPStatement
from app.schemas.clinical import DashboardStatsOut

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardStatsOut)
def get_dashboard_stats(db: Session = Depends(get_db)):
    consultations = (
        db.query(Consultation)
        .options(
            joinedload(Consultation.patient),
            joinedload(Consultation.doctor),
            joinedload(Consultation.soap_note)
            .joinedload(SOAPNote.statements)
            .joinedload(SOAPStatement.verification),
        )
        .order_by(Consultation.created_at.desc())
        .all()
    )

    total = len(consultations)
    demo_count = sum(1 for c in consultations if c.is_demo)
    real_count = total - demo_count
    processed = sum(1 for c in consultations if c.soap_note is not None)
    approved = sum(1 for c in consultations if c.approval_status == "approved")
    pending = sum(1 for c in consultations if c.soap_note is not None and c.approval_status != "approved")

    breakdown = {
        "SUPPORTED": 0,
        "PARTIALLY_SUPPORTED": 0,
        "UNSUPPORTED": 0,
        "CONTRADICTED": 0,
    }
    for c in consultations:
        if not c.soap_note:
            continue
        for st in c.soap_note.statements:
            if st.is_removed or st.is_missing_placeholder:
                continue
            if st.verification and st.verification.status in breakdown:
                breakdown[st.verification.status] += 1

    return DashboardStatsOut(
        total_consultations=total,
        real_consultations=real_count,
        demo_consultations=demo_count,
        processed_consultations=processed,
        pending_reviews=pending,
        approved_consultations=approved,
        verification_breakdown=breakdown,
        recent_consultations=[serialize_consultation_summary(c) for c in consultations[:15]],
    )
