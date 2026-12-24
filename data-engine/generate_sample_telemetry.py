"""
FinOpsFlow — Day 15: Synthetic Business Activity Telemetry Generator.

Generates deterministic, schema-accurate SYNTHETIC business telemetry CSVs for:
  - data/raw/telemetry/users.csv
  - data/raw/telemetry/api_requests.csv
  - data/raw/telemetry/transactions.csv

Dates align with the 14-day synthetic billing window (2026-12-01 to 2026-12-14)
created by generate_sample_billing.py so Week 3 unit economics models can join
cloud EffectiveCost against business activity metrics cleanly.
"""

from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd


RANDOM_SEED = 42
START_DATE = datetime(2026, 12, 1)
NUM_DAYS = 14
OUTPUT_DIR = Path("data/raw/telemetry")


def _weekday_multiplier(day: datetime) -> float:
    """Return subtle weekday/weekend traffic factor (Mon-Fri higher, Sat-Sun slightly lower)."""
    return 0.88 if day.weekday() >= 5 else 1.04


def generate_users_sample(rng: np.random.Generator) -> pd.DataFrame:
    """Generate daily active/free/premium user activity across regions and tiers."""
    segments = [
        {"user_tier": "free", "region": "ap-south-1", "environment": "production", "base_dau": 5200, "signup_rate": 0.045, "session_min": 14.5},
        {"user_tier": "free", "region": "central-india", "environment": "production", "base_dau": 3400, "signup_rate": 0.040, "session_min": 13.2},
        {"user_tier": "premium", "region": "ap-south-1", "environment": "production", "base_dau": 1650, "signup_rate": 0.025, "session_min": 31.0},
        {"user_tier": "premium", "region": "central-india", "environment": "production", "base_dau": 950, "signup_rate": 0.022, "session_min": 28.5},
    ]

    rows = []
    for day_offset in range(NUM_DAYS):
        day = START_DATE + timedelta(days=day_offset)
        date_str = day.strftime("%Y-%m-%d")
        growth = 1.0 + (day_offset * 0.008)
        wf = _weekday_multiplier(day)

        for seg in segments:
            noise = rng.uniform(0.95, 1.06)
            active_users = int(round(seg["base_dau"] * growth * wf * noise))
            new_signups = int(round(active_users * seg["signup_rate"] * rng.uniform(0.85, 1.15)))
            returning_users = max(active_users - new_signups, 0)
            avg_session = round(seg["session_min"] * rng.uniform(0.93, 1.08), 2)

            rows.append(
                {
                    "date": date_str,
                    "user_tier": seg["user_tier"],
                    "region": seg["region"],
                    "environment": seg["environment"],
                    "active_users": active_users,
                    "new_signups": new_signups,
                    "returning_users": returning_users,
                    "avg_session_minutes": avg_session,
                }
            )

    return pd.DataFrame(rows)


def generate_api_requests_sample(rng: np.random.Generator) -> pd.DataFrame:
    """Generate daily API request counts mapped to backend cloud providers/services."""
    endpoints = [
        {"provider_name": "AWS", "service_name": "AWSLambda", "endpoint": "/v1/orders", "environment": "production", "base_requests": 480000, "err_rate": 0.004, "latency_ms": 62.0},
        {"provider_name": "AWS", "service_name": "AmazonEC2", "endpoint": "/v1/compute/analytics", "environment": "production", "base_requests": 390000, "err_rate": 0.006, "latency_ms": 118.0},
        {"provider_name": "Azure", "service_name": "Azure App Service", "endpoint": "/v1/portal", "environment": "production", "base_requests": 290000, "err_rate": 0.005, "latency_ms": 94.0},
        {"provider_name": "Azure", "service_name": "Virtual Machines", "endpoint": "/v1/auth", "environment": "production", "base_requests": 210000, "err_rate": 0.003, "latency_ms": 48.0},
    ]

    rows = []
    for day_offset in range(NUM_DAYS):
        day = START_DATE + timedelta(days=day_offset)
        date_str = day.strftime("%Y-%m-%d")
        growth = 1.0 + (day_offset * 0.01)
        wf = _weekday_multiplier(day)

        for ep in endpoints:
            noise = rng.uniform(0.94, 1.07)
            req_count = int(round(ep["base_requests"] * growth * wf * noise))
            err_count = int(round(req_count * ep["err_rate"] * rng.uniform(0.80, 1.25)))
            latency = round(ep["latency_ms"] * rng.uniform(0.92, 1.12), 2)

            rows.append(
                {
                    "date": date_str,
                    "provider_name": ep["provider_name"],
                    "service_name": ep["service_name"],
                    "endpoint": ep["endpoint"],
                    "environment": ep["environment"],
                    "request_count": req_count,
                    "error_count": err_count,
                    "avg_latency_ms": latency,
                }
            )

    return pd.DataFrame(rows)


def generate_transactions_sample(rng: np.random.Generator) -> pd.DataFrame:
    """Generate daily business transaction volumes and gross transaction value (INR)."""
    tx_types = [
        {"transaction_type": "checkout", "user_tier": "free", "environment": "production", "base_tx": 13500, "fail_rate": 0.022, "avg_value_inr": 420.0},
        {"transaction_type": "checkout", "user_tier": "premium", "environment": "production", "base_tx": 9200, "fail_rate": 0.010, "avg_value_inr": 890.0},
        {"transaction_type": "subscription_renewal", "user_tier": "premium", "environment": "production", "base_tx": 2400, "fail_rate": 0.015, "avg_value_inr": 1499.0},
        {"transaction_type": "report_export", "user_tier": "premium", "environment": "analytics", "base_tx": 3800, "fail_rate": 0.008, "avg_value_inr": 75.0},
    ]

    rows = []
    for day_offset in range(NUM_DAYS):
        day = START_DATE + timedelta(days=day_offset)
        date_str = day.strftime("%Y-%m-%d")
        growth = 1.0 + (day_offset * 0.009)
        wf = _weekday_multiplier(day)

        for tx in tx_types:
            noise = rng.uniform(0.94, 1.06)
            success_tx = int(round(tx["base_tx"] * growth * wf * noise))
            failed_tx = int(round(success_tx * tx["fail_rate"] * rng.uniform(0.85, 1.20)))
            gtv = round(success_tx * tx["avg_value_inr"] * rng.uniform(0.96, 1.04), 2)

            rows.append(
                {
                    "date": date_str,
                    "transaction_type": tx["transaction_type"],
                    "user_tier": tx["user_tier"],
                    "environment": tx["environment"],
                    "successful_transactions": success_tx,
                    "failed_transactions": failed_tx,
                    "gross_transaction_value": gtv,
                    "currency": "INR",
                }
            )

    return pd.DataFrame(rows)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(RANDOM_SEED)

    users_df = generate_users_sample(rng)
    api_df = generate_api_requests_sample(rng)
    tx_df = generate_transactions_sample(rng)

    users_path = OUTPUT_DIR / "users.csv"
    api_path = OUTPUT_DIR / "api_requests.csv"
    tx_path = OUTPUT_DIR / "transactions.csv"

    users_df.to_csv(users_path, index=False)
    api_df.to_csv(api_path, index=False)
    tx_df.to_csv(tx_path, index=False)

    total_active = int(users_df["active_users"].sum())
    total_premium = int(users_df.loc[users_df["user_tier"] == "premium", "active_users"].sum())
    total_requests = int(api_df["request_count"].sum())
    total_tx = int(tx_df["successful_transactions"].sum())

    print(f"Generated {users_path}: {len(users_df)} rows | total user-days={total_active:,} (premium={total_premium:,})")
    print(f"Generated {api_path}: {len(api_df)} rows | total requests={total_requests:,}")
    print(f"Generated {tx_path}: {len(tx_df)} rows | total successful tx={total_tx:,}")


if __name__ == "__main__":
    main()
