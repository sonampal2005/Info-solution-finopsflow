"""
DUMMY PLACEHOLDER — Week 2 / Module 1: FOCUS 1.0 Standardization Engine.
Replace with real AWS/Azure/GCP column mappings to FOCUS 1.0 schema.
"""

FOCUS_REQUIRED_COLUMNS = [
    "ProviderName",
    "BillingAccountId",
    "ChargePeriodStart",
    "ServiceName",
    "ServiceCategory",
    "EffectiveCost",
    "BillingCurrency",
]


def standardize_to_focus(provider: str, records: list[dict]) -> list[dict]:
    """Stub mapper returning dummy FOCUS-formatted rows."""
    return [
        {
            "ProviderName": provider,
            "BillingAccountId": "dummy-account",
            "ChargePeriodStart": "2026-12-01",
            "ServiceName": "Compute",
            "ServiceCategory": "Compute",
            "EffectiveCost": 0.0,
            "BillingCurrency": "INR",
        }
        for _ in records
    ]
