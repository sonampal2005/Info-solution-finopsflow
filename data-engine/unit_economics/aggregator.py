"""
FinOpsFlow — Day 17 (Tasks 4, 5 & 6): Daily & Monthly Unit Economics Aggregator.

Connects Day 16 allocated FOCUS billing records with Day 15 business activity
telemetry, deduplicating billing rows, isolating currencies, and applying proper
aggregation rules across daily and monthly grains.
"""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import sys

import pandas as pd

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
_data_engine_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _data_engine_str:
    if _data_engine_str in sys.path:
        sys.path.remove(_data_engine_str)
    sys.path.insert(0, _data_engine_str)

from allocation.activity_loader import DEFAULT_TELEMETRY_DIR, load_business_activities
from ingestion.parquet_reader import read_parquet_file
from unit_economics.calculator import PeriodUnitEconomics, calculate_period_unit_economics
from unit_economics.metrics import to_decimal, validate_currency_code


DEFAULT_ALLOCATED_FOCUS_PATH = Path("data/standardized/allocated/allocated_focus.parquet")

# Explicit mapping from Day 16 Business Units to Unit Economics numerators.
API_BUSINESS_UNIT = "Core Platform & API"
TRANSACTION_BUSINESS_UNIT = "Commerce & Checkout"
ANALYTICS_BUSINESS_UNIT = "Data & Analytics"
PREMIUM_BUSINESS_UNIT = "Premium Users"  # Supported if provided; unavailable in Day 16 BU allocation


@dataclass(frozen=True)
class DataQualityDiagnostics:
    """Tracks data anomalies encountered while computing unit economics."""

    duplicate_billing_rows_dropped: int
    invalid_cost_rows_skipped: int
    missing_activity_dates: list[str]
    missing_billing_dates: list[str]
    unallocated_cloud_cost_by_currency: dict[str, str]
    invalid_denominators_count: int
    currencies_detected: list[str]
    unsupported_currency_conversion_note: str | None
    calculation_warnings: list[str]


@dataclass(frozen=True)
class UnitEconomicsAggregationResult:
    """Currency-isolated daily, monthly, and overall unit economics outputs plus diagnostics."""

    daily_metrics: list[PeriodUnitEconomics]
    monthly_metrics: list[PeriodUnitEconomics]
    overall_metrics: list[PeriodUnitEconomics]
    diagnostics: DataQualityDiagnostics
    allocation_assumptions: list[str]


def load_allocated_billing_for_unit_economics(
    allocated_parquet_path: str | Path = DEFAULT_ALLOCATED_FOCUS_PATH,
) -> pd.DataFrame:
    """Load Day 16 allocated FOCUS Parquet using the reusable Day 3 Parquet reader."""
    return read_parquet_file(allocated_parquet_path).dataframe.copy()


def _sanitize_allocated_billing(
    allocated_df: pd.DataFrame,
) -> tuple[pd.DataFrame, int, int, list[str]]:
    """
    Validate allocated billing rows, deduplicate exact allocation keys,
    and drop rows with invalid/non-numeric cost values while recording counts.
    """
    warnings: list[str] = []
    if allocated_df.empty:
        return allocated_df.copy(), 0, 0, ["Allocated billing dataset is empty."]

    df = allocated_df.copy()

    # Deduplicate on allocation_id if present, else (source_record_id, business_unit, billing_date)
    dup_count = 0
    if "allocation_id" in df.columns:
        before = len(df)
        df = df.drop_duplicates(subset=["allocation_id"], keep="first").reset_index(drop=True)
        dup_count = before - len(df)
    elif {"source_record_id", "business_unit", "billing_date"}.issubset(df.columns):
        before = len(df)
        df = df.drop_duplicates(
            subset=["source_record_id", "business_unit", "billing_date"], keep="first"
        ).reset_index(drop=True)
        dup_count = before - len(df)

    if dup_count > 0:
        warnings.append(f"Deduplicated {dup_count} duplicate allocated billing row(s) to prevent double-counting.")

    # Parse and validate costs safely
    parsed_costs = df["allocated_effective_cost"].apply(lambda v: to_decimal(v, allow_negative=True))
    invalid_mask = parsed_costs.isna()
    invalid_cost_count = int(invalid_mask.sum())
    if invalid_cost_count > 0:
        warnings.append(f"Excluded {invalid_cost_count} billing row(s) with invalid/non-numeric cost values.")
        df = df.loc[~invalid_mask].copy()
        df["_clean_cost"] = parsed_costs.loc[~invalid_mask]
    else:
        df["_clean_cost"] = parsed_costs

    df["billing_date"] = pd.to_datetime(df["billing_date"]).dt.date
    if "billing_month" not in df.columns:
        df["billing_month"] = pd.to_datetime(df["billing_date"]).dt.strftime("%Y-%m")
    df["billing_currency"] = df["billing_currency"].apply(validate_currency_code)

    return df, dup_count, invalid_cost_count, warnings


def _prepare_daily_activity_table(
    users_df: pd.DataFrame,
    api_df: pd.DataFrame,
    tx_df: pd.DataFrame,
) -> tuple[pd.DataFrame, bool]:
    """
    Aggregate users, api_requests, and transactions separately to daily grain
    before joining to avoid fan-out cost inflation.

    Returns (daily_activity_df, has_unique_user_id).
    """
    has_user_id = not users_df.empty and "user_id" in users_df.columns

    # Users daily aggregation
    if users_df.empty:
        u_daily = pd.DataFrame(columns=["activity_date", "active_users", "premium_users"])
    else:
        u = users_df.copy()
        u["activity_date"] = pd.to_datetime(u["date"] if "date" in u.columns else u["activity_date"]).dt.date
        u["user_tier_norm"] = u["user_tier"].astype(str).str.strip().str.lower()
        u["active_users"] = pd.to_numeric(u["active_users"], errors="coerce").fillna(0)
        u_daily = (
            u.groupby("activity_date", as_index=False)
            .apply(
                lambda g: pd.Series(
                    {
                        "active_users": float(g["active_users"].sum()),
                        "premium_users": float(
                            g.loc[g["user_tier_norm"] == "premium", "active_users"].sum()
                        ),
                    }
                ),
                include_groups=False,
            )
            .reset_index(drop=True)
        )

    # API requests daily aggregation
    if api_df.empty:
        a_daily = pd.DataFrame(columns=["activity_date", "api_requests"])
    else:
        a = api_df.copy()
        a["activity_date"] = pd.to_datetime(a["date"] if "date" in a.columns else a["activity_date"]).dt.date
        a["request_count"] = pd.to_numeric(a["request_count"], errors="coerce").fillna(0)
        a_daily = (
            a.groupby("activity_date", as_index=False)["request_count"]
            .sum()
            .rename(columns={"request_count": "api_requests"})
        )

    # Transactions daily aggregation
    if tx_df.empty:
        t_daily = pd.DataFrame(columns=["activity_date", "successful_transactions"])
    else:
        t = tx_df.copy()
        t["activity_date"] = pd.to_datetime(t["date"] if "date" in t.columns else t["activity_date"]).dt.date
        t["successful_transactions"] = pd.to_numeric(t["successful_transactions"], errors="coerce").fillna(0)
        t_daily = (
            t.groupby("activity_date", as_index=False)["successful_transactions"]
            .sum()
        )

    # Outer merge across activity domains so partial domain coverage is preserved cleanly
    merged = u_daily.merge(a_daily, on="activity_date", how="outer").merge(t_daily, on="activity_date", how="outer")
    if not merged.empty:
        merged["activity_month"] = pd.to_datetime(merged["activity_date"]).dt.strftime("%Y-%m")
    else:
        merged = pd.DataFrame(
            columns=["activity_date", "activity_month", "active_users", "premium_users", "api_requests", "successful_transactions"]
        )
    return merged, has_user_id


def _sum_cost_by_bu(df_slice: pd.DataFrame, target_bu: str) -> Decimal:
    mask = df_slice["business_unit"] == target_bu
    return sum(df_slice.loc[mask, "_clean_cost"].tolist(), Decimal("0.000000"))


def compute_unit_economics(
    allocated_df: pd.DataFrame,
    users_df: pd.DataFrame,
    api_requests_df: pd.DataFrame,
    transactions_df: pd.DataFrame,
) -> UnitEconomicsAggregationResult:
    """
    Compute daily, monthly, and overall FinOps unit economics strictly isolated by currency.
    """
    clean_billing, dup_dropped, invalid_costs, base_warnings = _sanitize_allocated_billing(allocated_df)
    daily_activity, has_user_id = _prepare_daily_activity_table(users_df, api_requests_df, transactions_df)

    if clean_billing.empty:
        diagnostics = DataQualityDiagnostics(
            duplicate_billing_rows_dropped=dup_dropped,
            invalid_cost_rows_skipped=invalid_costs,
            missing_activity_dates=[],
            missing_billing_dates=sorted(d.isoformat() for d in daily_activity["activity_date"].dropna()) if not daily_activity.empty else [],
            unallocated_cloud_cost_by_currency={},
            invalid_denominators_count=0,
            currencies_detected=[],
            unsupported_currency_conversion_note=None,
            calculation_warnings=base_warnings or ["No valid billing rows available."],
        )
        return UnitEconomicsAggregationResult(
            daily_metrics=[],
            monthly_metrics=[],
            overall_metrics=[],
            diagnostics=diagnostics,
            allocation_assumptions=[],
        )

    billing_dates = set(clean_billing["billing_date"].unique())
    activity_dates = set(daily_activity["activity_date"].dropna().unique()) if not daily_activity.empty else set()
    missing_activity_dates = sorted(d.isoformat() for d in (billing_dates - activity_dates))
    missing_billing_dates = sorted(d.isoformat() for d in (activity_dates - billing_dates))

    activity_lookup = (
        daily_activity.set_index("activity_date").to_dict(orient="index")
        if not daily_activity.empty
        else {}
    )

    currencies = sorted(clean_billing["billing_currency"].unique())
    conversion_note = (
        f"Multiple billing currencies detected {currencies}; FX conversion is not enabled, so metrics are reported separately per currency."
        if len(currencies) > 1
        else None
    )

    has_premium_bu = bool((clean_billing["business_unit"] == PREMIUM_BUSINESS_UNIT).any())
    premium_unavailable_reason = (
        None
        if has_premium_bu
        else "No dedicated 'Premium Users' allocation bucket in Day 16 output; not fabricated."
    )

    assumptions = [
        "Total Cloud Spending sums deduplicated Day 16 allocated EffectiveCost separately per currency.",
        "Cost per Active User uses total allocated platform EffectiveCost (excluding unallocated cost if present, or total platform cost) / Active Users.",
        f"Cost per API Request uses allocated EffectiveCost for '{API_BUSINESS_UNIT}' / api_requests.",
        f"Cost per Transaction uses allocated EffectiveCost for '{TRANSACTION_BUSINESS_UNIT}' / successful_transactions.",
        (
            f"Cost per Premium User uses allocated EffectiveCost for '{PREMIUM_BUSINESS_UNIT}' / premium_users."
            if has_premium_bu
            else "Cost per Premium User is marked unavailable because Day 16 allocates by Business Unit rather than user tier."
        ),
        (
            "Monthly Active Users uses unique user_id counts."
            if has_user_id
            else "Monthly Active/Premium User denominator uses Average Daily Active Users (AVG DAU) across billing days because users.csv has no user_id; daily DAU is never summed as unique MAU."
        ),
    ]

    daily_metrics: list[PeriodUnitEconomics] = []
    monthly_metrics: list[PeriodUnitEconomics] = []
    overall_metrics: list[PeriodUnitEconomics] = []
    unalloc_by_currency: dict[str, str] = {}
    all_warnings = list(base_warnings)
    if conversion_note:
        all_warnings.append(conversion_note)
    if missing_activity_dates:
        all_warnings.append(f"Missing business activity data on billing date(s): {missing_activity_dates}")
    if missing_billing_dates:
        all_warnings.append(f"Missing allocated billing records on activity date(s): {missing_billing_dates}")

    invalid_denom_count = 0

    for currency in currencies:
        curr_df = clean_billing[clean_billing["billing_currency"] == currency]
        curr_unalloc_total = sum(
            curr_df.loc[curr_df["is_unallocated"] | (curr_df["business_unit"] == "Unallocated"), "_clean_cost"].tolist(),
            Decimal("0.000000"),
        )
        unalloc_by_currency[currency] = str(curr_unalloc_total.quantize(Decimal("0.01")))

        # --- Task 4: Daily Unit Economics ---
        for b_date in sorted(curr_df["billing_date"].unique()):
            day_df = curr_df[curr_df["billing_date"] == b_date]
            total_cost = sum(day_df["_clean_cost"].tolist(), Decimal("0.000000"))
            unalloc_cost = sum(
                day_df.loc[day_df["is_unallocated"] | (day_df["business_unit"] == "Unallocated"), "_clean_cost"].tolist(),
                Decimal("0.000000"),
            )
            active_platform_cost = total_cost - unalloc_cost
            api_cost = _sum_cost_by_bu(day_df, API_BUSINESS_UNIT)
            tx_cost = _sum_cost_by_bu(day_df, TRANSACTION_BUSINESS_UNIT)
            analytics_cost = _sum_cost_by_bu(day_df, ANALYTICS_BUSINESS_UNIT)
            premium_cost = _sum_cost_by_bu(day_df, PREMIUM_BUSINESS_UNIT) if has_premium_bu else None

            act_row = activity_lookup.get(b_date)
            au = int(round(act_row["active_users"])) if act_row and pd.notna(act_row.get("active_users")) else None
            pu = int(round(act_row["premium_users"])) if act_row and pd.notna(act_row.get("premium_users")) else None
            reqs = int(round(act_row["api_requests"])) if act_row and pd.notna(act_row.get("api_requests")) else None
            txs = int(round(act_row["successful_transactions"])) if act_row and pd.notna(act_row.get("successful_transactions")) else None

            day_ue = calculate_period_unit_economics(
                period_label=b_date.isoformat(),
                period_type="daily",
                currency=currency,
                total_cloud_spending=total_cost,
                active_user_allocated_cost=active_platform_cost if active_platform_cost > Decimal("0") or unalloc_cost == Decimal("0") else None,
                premium_user_allocated_cost=premium_cost,
                api_allocated_cost=api_cost,
                transaction_allocated_cost=tx_cost,
                analytics_allocated_cost=analytics_cost,
                unallocated_cloud_cost=unalloc_cost,
                active_users=au,
                premium_users=pu,
                api_requests=reqs,
                successful_transactions=txs,
                premium_unavailable_reason=premium_unavailable_reason,
            )
            for c in (day_ue.cost_per_active_user, day_ue.cost_per_api_request, day_ue.cost_per_transaction):
                if c.status in ("zero_denominator", "invalid_input"):
                    invalid_denom_count += 1
            daily_metrics.append(day_ue)

        # --- Task 5: Monthly Unit Economics ---
        for b_month in sorted(curr_df["billing_month"].unique()):
            m_df = curr_df[curr_df["billing_month"] == b_month]
            m_total = sum(m_df["_clean_cost"].tolist(), Decimal("0.000000"))
            m_unalloc = sum(
                m_df.loc[m_df["is_unallocated"] | (m_df["business_unit"] == "Unallocated"), "_clean_cost"].tolist(),
                Decimal("0.000000"),
            )
            m_active_cost = m_total - m_unalloc
            m_api_cost = _sum_cost_by_bu(m_df, API_BUSINESS_UNIT)
            m_tx_cost = _sum_cost_by_bu(m_df, TRANSACTION_BUSINESS_UNIT)
            m_analytics_cost = _sum_cost_by_bu(m_df, ANALYTICS_BUSINESS_UNIT)
            m_premium_cost = _sum_cost_by_bu(m_df, PREMIUM_BUSINESS_UNIT) if has_premium_bu else None

            m_act = daily_activity[daily_activity["activity_month"] == b_month] if not daily_activity.empty else pd.DataFrame()
            if m_act.empty:
                m_au = m_pu = m_reqs = m_txs = None
            else:
                if has_user_id:
                    m_u = users_df.copy()
                    m_u["_m"] = pd.to_datetime(m_u["date"]).dt.strftime("%Y-%m")
                    m_u = m_u[m_u["_m"] == b_month]
                    m_au = int(m_u["user_id"].nunique())
                    m_pu = int(m_u.loc[m_u["user_tier"].str.lower() == "premium", "user_id"].nunique())
                else:
                    # Avg DAU across active days in the month (never sum daily DAU into MAU)
                    valid_au = m_act["active_users"].dropna()
                    valid_pu = m_act["premium_users"].dropna()
                    m_au = round(float(valid_au.mean()), 2) if not valid_au.empty else None
                    m_pu = round(float(valid_pu.mean()), 2) if not valid_pu.empty else None

                valid_reqs = m_act["api_requests"].dropna()
                valid_txs = m_act["successful_transactions"].dropna()
                m_reqs = int(round(float(valid_reqs.sum()))) if not valid_reqs.empty else None
                m_txs = int(round(float(valid_txs.sum()))) if not valid_txs.empty else None

            m_ue = calculate_period_unit_economics(
                period_label=b_month,
                period_type="monthly",
                currency=currency,
                total_cloud_spending=m_total,
                active_user_allocated_cost=m_active_cost if m_active_cost > Decimal("0") or m_unalloc == Decimal("0") else None,
                premium_user_allocated_cost=m_premium_cost,
                api_allocated_cost=m_api_cost,
                transaction_allocated_cost=m_tx_cost,
                analytics_allocated_cost=m_analytics_cost,
                unallocated_cloud_cost=m_unalloc,
                active_users=m_au,
                premium_users=m_pu,
                api_requests=m_reqs,
                successful_transactions=m_txs,
                premium_unavailable_reason=premium_unavailable_reason,
            )
            monthly_metrics.append(m_ue)

        # --- Overall Summary for this Currency ---
        o_total = sum(curr_df["_clean_cost"].tolist(), Decimal("0.000000"))
        o_active_cost = o_total - curr_unalloc_total
        o_api_cost = _sum_cost_by_bu(curr_df, API_BUSINESS_UNIT)
        o_tx_cost = _sum_cost_by_bu(curr_df, TRANSACTION_BUSINESS_UNIT)
        o_analytics_cost = _sum_cost_by_bu(curr_df, ANALYTICS_BUSINESS_UNIT)
        o_premium_cost = _sum_cost_by_bu(curr_df, PREMIUM_BUSINESS_UNIT) if has_premium_bu else None

        if daily_activity.empty:
            o_au = o_pu = o_reqs = o_txs = None
        else:
            if has_user_id:
                o_au = int(users_df["user_id"].nunique())
                o_pu = int(users_df.loc[users_df["user_tier"].str.lower() == "premium", "user_id"].nunique())
            else:
                valid_au = daily_activity["active_users"].dropna()
                valid_pu = daily_activity["premium_users"].dropna()
                o_au = round(float(valid_au.mean()), 2) if not valid_au.empty else None
                o_pu = round(float(valid_pu.mean()), 2) if not valid_pu.empty else None
            valid_reqs = daily_activity["api_requests"].dropna()
            valid_txs = daily_activity["successful_transactions"].dropna()
            o_reqs = int(round(float(valid_reqs.sum()))) if not valid_reqs.empty else None
            o_txs = int(round(float(valid_txs.sum()))) if not valid_txs.empty else None

        overall_metrics.append(
            calculate_period_unit_economics(
                period_label="overall",
                period_type="overall",
                currency=currency,
                total_cloud_spending=o_total,
                active_user_allocated_cost=o_active_cost if o_active_cost > Decimal("0") or curr_unalloc_total == Decimal("0") else None,
                premium_user_allocated_cost=o_premium_cost,
                api_allocated_cost=o_api_cost,
                transaction_allocated_cost=o_tx_cost,
                analytics_allocated_cost=o_analytics_cost,
                unallocated_cloud_cost=curr_unalloc_total,
                active_users=o_au,
                premium_users=o_pu,
                api_requests=o_reqs,
                successful_transactions=o_txs,
                premium_unavailable_reason=premium_unavailable_reason,
            )
        )

    if premium_unavailable_reason:
        all_warnings.append(premium_unavailable_reason)

    diagnostics = DataQualityDiagnostics(
        duplicate_billing_rows_dropped=dup_dropped,
        invalid_cost_rows_skipped=invalid_costs,
        missing_activity_dates=missing_activity_dates,
        missing_billing_dates=missing_billing_dates,
        unallocated_cloud_cost_by_currency=unalloc_by_currency,
        invalid_denominators_count=invalid_denom_count,
        currencies_detected=currencies,
        unsupported_currency_conversion_note=conversion_note,
        calculation_warnings=all_warnings,
    )

    return UnitEconomicsAggregationResult(
        daily_metrics=daily_metrics,
        monthly_metrics=monthly_metrics,
        overall_metrics=overall_metrics,
        diagnostics=diagnostics,
        allocation_assumptions=assumptions,
    )
