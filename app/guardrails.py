from __future__ import annotations

from dataclasses import dataclass


@dataclass
class QuoteEvaluation:
    service_type: str
    floor_price_usd: float
    quoted_price_usd: float
    discount_pct: float
    confidence_score: float
    qa_status: str
    flag_reasons: list[str]
    draft_subject: str
    draft_body: str


SERVICE_BASE_RATES: dict[str, tuple[float, float, float]] = {
    "residential_pest_treatment": (165.0, 0.03, 180.0),
    "commercial_termite_inspection": (320.0, 0.05, 380.0),
    "hvac_seasonal_tuneup": (145.0, 0.02, 145.0),
    "emergency_rodent_exclusion": (350.0, 0.06, 420.0),
}


def sanitize_copy(text: str) -> str:
    return (
        text.replace("\u00e2\u0080\u0094", " - ")
        .replace("\u00e2\u0080\u0093", " - ")
        .replace("\u00e2\u0080\u0099", "'")
        .replace(" \u00e2 ", " - ")
        .replace("\u00e2", " - ")
        .replace("\\r\\n", "\n")
        .replace("\\n", "\n")
        .replace("\\u0026", "&")
    )


def evaluate_lead_quote(
    *,
    service_type: str,
    property_sqft: int,
    customer_name: str,
    proposed_quote_override_usd: float | None = None,
    notes: str | None = None,
) -> QuoteEvaluation:
    base_price, per_sqft, min_floor = SERVICE_BASE_RATES.get(
        service_type,
        (175.0, 0.03, 175.0),
    )
    calculated_estimate = round(base_price + (property_sqft * per_sqft), 2)
    floor_price = round(max(min_floor, calculated_estimate * 0.85), 2)

    quoted_price = (
        round(float(proposed_quote_override_usd), 2)
        if proposed_quote_override_usd is not None
        else calculated_estimate
    )

    discount_pct = (
        round(max(0.0, ((calculated_estimate - quoted_price) / calculated_estimate) * 100.0), 2)
        if calculated_estimate > 0 and quoted_price < calculated_estimate
        else 0.0
    )

    flag_reasons: list[str] = []
    if quoted_price < floor_price:
        flag_reasons.append(
            f"Proposed quote (${quoted_price:.2f}) is below floor price (${floor_price:.2f})."
        )
    if discount_pct > 25.0:
        flag_reasons.append(f"Discount ({discount_pct:.1f}%) exceeds 25% threshold.")

    qa_status = "flagged_for_review" if flag_reasons else "ready_for_approval"
    confidence_score = 0.72 if flag_reasons else 0.94

    service_label = service_type.replace("_", " ").title()
    subject = sanitize_copy(f"Estimate for {service_label} - {customer_name}")
    body = sanitize_copy(
        f"Hi {customer_name},\n\n"
        f"Thank you for reaching out regarding {service_type.replace('_', ' ')}. "
        f"Based on your property details ({property_sqft:,} sq ft), your estimated service total "
        f"is ${quoted_price:.2f}.\n\n"
        f"We have technicians available in your Dallas service area this week and can confirm "
        f"an arrival window as soon as you reply.\n\n"
        f"Best regards,\nDallas Service Operations Team"
    )
    if notes:
        body = sanitize_copy(f"{body}\n\nInternal Note: {notes}")

    return QuoteEvaluation(
        service_type=service_type,
        floor_price_usd=floor_price,
        quoted_price_usd=quoted_price,
        discount_pct=discount_pct,
        confidence_score=confidence_score,
        qa_status=qa_status,
        flag_reasons=flag_reasons,
        draft_subject=subject,
        draft_body=body,
    )