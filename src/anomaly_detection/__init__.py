"""
DUMMY PLACEHOLDER — Week 4 / Module 5: ML Anomaly Detection (Isolation Forest).
Replace with Scikit-learn Isolation Forest training, scoring, and webhook alerts.
"""


def detect_cost_anomalies_placeholder(daily_costs: list[dict]) -> list[dict]:
    """Stub detector returning a sample placeholder anomaly response."""
    return [
        {
            "date": item.get("date", "2026-12-01"),
            "service": item.get("service", "AmazonEC2"),
            "cost": item.get("cost", 0.0),
            "is_anomaly": False,
            "note": "Dummy placeholder output",
        }
        for item in daily_costs
    ]
