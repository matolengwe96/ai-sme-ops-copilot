from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.guardrails import evaluate_lead_quote, sanitize_copy
from app.models import TriageItem
from app.schemas import CallEventIn, EventIngestOut, LeadEventIn

router = APIRouter(prefix="/v1/events", tags=["events"])


@router.post("/leads", response_model=EventIngestOut)
async def ingest_lead_event(
    payload: LeadEventIn,
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(select(TriageItem).where(TriageItem.event_id == payload.event_id))
    ).scalar_one_or_none()

    if existing is not None:
        out = EventIngestOut(
            status="duplicate_ignored",
            event_id=existing.event_id,
            triage_item_id=existing.id,
            qa_status=existing.qa_status,
            flag_reasons=list(existing.flag_reasons or []),
        )
        return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=out.model_dump(mode="json"))

    evaluation = evaluate_lead_quote(
        service_type=payload.service_type,
        property_sqft=payload.property_sqft,
        customer_name=payload.customer_name,
        proposed_quote_override_usd=payload.proposed_quote_override_usd,
        notes=payload.notes,
    )

    item = TriageItem(
        event_id=payload.event_id,
        item_type="quote_draft",
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        urgency="high" if evaluation.flag_reasons else "normal",
        service_type=evaluation.service_type,
        property_sqft=payload.property_sqft,
        quoted_price_usd=evaluation.quoted_price_usd,
        floor_price_usd=evaluation.floor_price_usd,
        discount_pct=evaluation.discount_pct,
        confidence_score=evaluation.confidence_score,
        draft_subject=evaluation.draft_subject,
        draft_body=evaluation.draft_body,
        qa_status=evaluation.qa_status,
        flag_reasons=evaluation.flag_reasons,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)

    out = EventIngestOut(
        status="accepted",
        event_id=item.event_id,
        triage_item_id=item.id,
        qa_status=item.qa_status,
        flag_reasons=list(item.flag_reasons or []),
    )
    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=out.model_dump(mode="json"))


@router.post("/calls", response_model=EventIngestOut)
async def ingest_call_event(
    payload: CallEventIn,
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(select(TriageItem).where(TriageItem.event_id == payload.event_id))
    ).scalar_one_or_none()

    if existing is not None:
        out = EventIngestOut(
            status="duplicate_ignored",
            event_id=existing.event_id,
            triage_item_id=existing.id,
            qa_status=existing.qa_status,
            flag_reasons=list(existing.flag_reasons or []),
        )
        return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=out.model_dump(mode="json"))

    clean_summary = sanitize_copy(payload.summary or payload.transcript[:200])
    clean_transcript = sanitize_copy(payload.transcript)
    contact_label = payload.caller_phone or payload.source or "inbound_call"

    flag_reasons: list[str] = []
    if payload.urgency.lower() in {"urgent", "emergency", "high"}:
        flag_reasons.append(f"High-urgency inbound call ({payload.urgency}).")

    qa_status = "flagged_for_review" if flag_reasons else "ready_for_approval"

    item = TriageItem(
        event_id=payload.event_id,
        item_type="call_summary",
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        caller_phone=payload.caller_phone,
        urgency=payload.urgency,
        confidence_score=0.92,
        draft_subject=sanitize_copy(f"Call Summary - {payload.customer_name} ({contact_label})"),
        draft_body=sanitize_copy(
            f"Summary ({payload.duration_seconds}s): {clean_summary}\n\nTranscript:\n{clean_transcript}"
        ),
        qa_status=qa_status,
        flag_reasons=flag_reasons,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)

    out = EventIngestOut(
        status="accepted",
        event_id=item.event_id,
        triage_item_id=item.id,
        qa_status=item.qa_status,
        flag_reasons=list(item.flag_reasons or []),
    )
    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=out.model_dump(mode="json"))