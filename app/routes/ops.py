from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.guardrails import sanitize_copy
from app.models import ApprovalAudit, TriageItem
from app.schemas import OperatorDecisionIn, TriageItemOut

router = APIRouter(prefix="/v1/ops", tags=["ops"])


def _clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    return sanitize_copy(value)


def _serialize_item(item: TriageItem) -> dict[str, Any]:
    data = TriageItemOut.model_validate(item).model_dump(mode="json")
    if isinstance(data.get("draft_subject"), str):
        data["draft_subject"] = _clean_optional_text(data["draft_subject"])
    if isinstance(data.get("draft_body"), str):
        data["draft_body"] = _clean_optional_text(data["draft_body"])
    return data


@router.get("/queue")
async def get_queue(
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(TriageItem).order_by(TriageItem.created_at.desc()))
    ).scalars().all()
    payload = [_serialize_item(row) for row in rows]
    return JSONResponse(content=payload)


@router.post("/queue/{item_id}/decision")
async def decide_queue_item(
    item_id: str,
    decision_in: OperatorDecisionIn,
    db: AsyncSession = Depends(get_db),
):
    try:
        parsed_id = uuid.UUID(item_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Triage item not found.",
        ) from exc

    item = (
        await db.execute(select(TriageItem).where(TriageItem.id == parsed_id))
    ).scalar_one_or_none()

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Triage item not found.",
        )

    previous_price = float(item.quoted_price_usd) if item.quoted_price_usd is not None else 0.0

    if decision_in.decision == "reject":
        item.qa_status = "rejected"
        final_price = previous_price
    else:
        if decision_in.corrected_price_usd is not None:
            item.quoted_price_usd = round(float(decision_in.corrected_price_usd), 2)
        if decision_in.corrected_draft_body is not None:
            item.draft_body = _clean_optional_text(decision_in.corrected_draft_body)
        item.qa_status = "approved_sent"
        item.flag_reasons = []
        final_price = (
            float(item.quoted_price_usd)
            if item.quoted_price_usd is not None
            else previous_price
        )

    audit = ApprovalAudit(
        triage_item_id=item.id,
        reviewer=decision_in.reviewer,
        decision=decision_in.decision,
        previous_price_usd=previous_price,
        final_price_usd=final_price,
        notes=decision_in.notes,
    )
    db.add(audit)

    await db.commit()
    await db.refresh(item)

    return JSONResponse(content=_serialize_item(item))


@router.get("/digest")
async def get_morning_digest(
    db: AsyncSession = Depends(get_db),
):
    items = (await db.execute(select(TriageItem))).scalars().all()

    total_leads = sum(1 for i in items if i.item_type == "quote_draft")
    total_calls = sum(1 for i in items if i.item_type != "quote_draft")
    ready_count = sum(1 for i in items if i.qa_status == "ready_for_approval")
    held_count = sum(
        1 for i in items if i.qa_status in {"flagged_for_review", "held_for_review"}
    )
    approved_count = sum(
        1 for i in items if i.qa_status in {"approved_sent", "approved"}
    )

    flagged_items = [
        _serialize_item(i) for i in items if i.flag_reasons
    ]

    headline = sanitize_copy("7:45 AM Daily Operations & Quote QA Digest")
    brief = sanitize_copy(
        f"Morning Ops Brief: {total_leads} new lead quote(s) processed and "
        f"{total_calls} call(s) summarized. {ready_count} item(s) are ready for quick approval, "
        f"{held_count} item(s) were automatically held before sending due to pricing or "
        f"escalation guardrails, and {approved_count} item(s) are approved/sent."
    )

    digest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "headline": headline,
        "total_leads_processed": total_leads,
        "total_calls_summarized": total_calls,
        "ready_for_approval_count": ready_count,
        "held_policy_violations_count": held_count,
        "approved_and_sent_count": approved_count,
        "plain_english_brief": brief,
        "flagged_items": flagged_items,
    }
    return JSONResponse(content=digest)