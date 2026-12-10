"""
DUMMY PLACEHOLDER — Week 3 / Module 4: Unit Economics Engine.
Replace with real allocation logic joining standardized billing with DAU/API telemetry.
"""


def calculate_cost_per_active_user(total_cost: float, daily_active_users: int) -> float:
    """Stub calculation for Cost Per Active User."""
    if daily_active_users <= 0:
        return 0.0
    return round(total_cost / daily_active_users, 4)
