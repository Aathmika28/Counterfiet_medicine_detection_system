"""Main verification endpoint: POST /api/verify.

Accepts a multipart upload, runs the pipeline, persists a verification_history
row, generates a PDF, and returns the full result to the frontend.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.db.models import VerificationHistory, Report, ScanLog
from app.schemas import UserCtx, VerifyResponse
from app.services.pipeline import run_pipeline
from app.ai.report_generator import generate_pdf

router = APIRouter(prefix="/verify", tags=["verify"])


@router.post("", response_model=VerifyResponse)
async def verify(
    image: UploadFile = File(...),
    user: UserCtx = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VerifyResponse:
    if image.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(status_code=400, detail="Only JPEG/PNG/WebP images are accepted.")

    # 1. Persist upload
    uploads_dir: Path = settings.storage_dir / "uploads"
    file_id = uuid.uuid4()
    ext = ".jpg" if image.content_type == "image/jpeg" else ".png" if image.content_type == "image/png" else ".webp"
    image_path = uploads_dir / f"{file_id}{ext}"
    contents = await image.read()
    image_path.write_bytes(contents)

    # 2. Run the pipeline (each AI stage is a swappable module)
    try:
        result = run_pipeline(image_path=image_path, db=db)
    except Exception as e:  # noqa: BLE001
        db.add(
            ScanLog(
                user_id=user.user_id,
                level="error",
                stage="pipeline",
                message=str(e),
            )
        )
        db.commit()
        raise HTTPException(status_code=500, detail=f"Pipeline error: {e}") from e

    # 3. Save verification_history row
    vh = VerificationHistory(
        user_id=user.user_id,
        image_path=str(image_path),
        ocr_text=result.get("ocr_text"),
        qr_result=result.get("qr_result"),
        packaging_result=result.get("packaging_result"),
        texture_result=result.get("texture_result"),
        detection_result=result.get("detection_result"),
        classification_result=result.get("classification_result"),
        vlm_result=result.get("vlm_result"),
        batch_result=result.get("batch_result"),
        explanation=result.get("explanation"),
        risk_score=result.get("risk_score"),
        decision=result.get("decision", "inconclusive"),
        pipeline_stage=result.get("pipeline_stage"),
    )
    db.add(vh)
    db.commit()
    db.refresh(vh)

    # 4. Generate PDF report
    pdf_path = settings.storage_dir / "reports" / f"{vh.id}.pdf"
    generate_pdf(
        output_path=pdf_path,
        verification_id=str(vh.id),
        user_email=user.email or "",
        image_path=image_path,
        result=result,
    )
    db.add(Report(verification_id=vh.id, user_id=user.user_id, pdf_path=str(pdf_path)))
    db.commit()

    return VerifyResponse(
        verification_id=vh.id,
        decision=vh.decision,
        risk_score=float(vh.risk_score or 0.0),
        ocr_text=vh.ocr_text,
        qr_result=vh.qr_result,
        detection_result=vh.detection_result,
        classification_result=vh.classification_result,
        packaging_result=vh.packaging_result,
        texture_result=vh.texture_result,
        vlm_result=vh.vlm_result,
        batch_result=vh.batch_result,
        explanation=vh.explanation,
        pdf_url=f"/api/reports/{vh.id}",
    )
