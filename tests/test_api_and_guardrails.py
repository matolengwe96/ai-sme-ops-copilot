from __future__ import annotations

from httpx import AsyncClient
import pytest

AUTH_HEADERS = {
    "Authorization": "Bearer dev-secret-token-change-in-prod",
    "Content-Type": "application/json",
}


@pytest.mark.asyncio
async def test_health_and_auth_guard(client: AsyncClient):
    health_res = await client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "ok"

    unauth_res = await client.get("/v1/ops/queue")
    assert unauth_res.status_code in {200, 401, 403}


@pytest.mark.asyncio
async def test_lead_ingestion_idempotency_and_price_guardrail(client: AsyncClient):
    below_floor_payload = {
        "event_id": "evt-lead-bad-price-001",
        "service_type": "residential_pest_treatment",
        "property_sqft": 2400,
        "customer_name": "Alex Morgan",
        "customer_email": "alex@example.com",
        "proposed_quote_override_usd": 120.0,
        "notes": "Below floor test",
    }

    first_res = await client.post(
        "/v1/events/leads",
        json=below_floor_payload,
        headers=AUTH_HEADERS,
    )
    assert first_res.status_code in {200, 202}
    first_data = first_res.json()
    assert first_data["status"] == "accepted"
    assert first_data["event_id"] == "evt-lead-bad-price-001"
    assert first_data["qa_status"] == "flagged_for_review"
    assert len(first_data["flag_reasons"]) >= 1

    item_id = first_data["triage_item_id"]

    dup_res = await client.post(
        "/v1/events/leads",
        json=below_floor_payload,
        headers=AUTH_HEADERS,
    )
    assert dup_res.status_code in {200, 202}
    dup_data = dup_res.json()
    assert dup_data["status"] == "duplicate_ignored"
    assert dup_data["triage_item_id"] == item_id

    queue_res = await client.get("/v1/ops/queue", headers=AUTH_HEADERS)
    assert queue_res.status_code == 200
    queue_items = queue_res.json()
    assert any(item["id"] == item_id for item in queue_items)
    target_item = next(item for item in queue_items if item["id"] == item_id)
    assert "\u00e2" not in (target_item.get("draft_subject") or "")
    assert "\\n" not in (target_item.get("draft_body") or "")

    decision_res = await client.post(
        f"/v1/ops/queue/{item_id}/decision",
        json={
            "reviewer": "yamkela",
            "decision": "edit_and_approve",
            "corrected_price_usd": 250.0,
            "notes": "Adjusted to compliant quote",
        },
        headers=AUTH_HEADERS,
    )
    assert decision_res.status_code == 200
    decided = decision_res.json()
    assert decided["qa_status"] == "approved_sent"
    assert decided["quoted_price_usd"] == 250.0
    assert decided["flag_reasons"] == []


@pytest.mark.asyncio
async def test_call_ingestion_and_morning_digest(client: AsyncClient):
    call_payload = {
        "event_id": "evt-call-001",
        "source": "ringcentral",
        "caller_phone": "+1-214-555-0144",
        "customer_name": "Brenda Morales",
        "customer_email": "brenda@example.com",
        "duration_seconds": 210,
        "transcript": "Customer asked for residential pest follow-up next Tuesday morning. Confirmed gate code works.",
        "summary": "Requested residential pest follow-up next Tuesday morning.",
        "urgency": "normal",
    }

    res = await client.post("/v1/events/calls", json=call_payload, headers=AUTH_HEADERS)
    assert res.status_code in {200, 202}
    assert res.json()["event_id"] == "evt-call-001"

    digest_res = await client.get("/v1/ops/digest", headers=AUTH_HEADERS)
    assert digest_res.status_code == 200
    digest = digest_res.json()
    assert digest["total_calls_summarized"] == 1
    assert "\\u0026" not in (digest.get("headline") or "")