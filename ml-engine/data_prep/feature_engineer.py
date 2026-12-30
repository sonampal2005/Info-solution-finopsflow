"""
FinOpsFlow: Leakage-Free Cleaning & Feature Engineering for Cloud Spend Anomaly Detection.

Handles:
  1. Missing values, duplicate billing rows, invalid/non-finite costs, and ISO currency consistency.
  2. Entity-grouped daily aggregation (`provider_name`, `service_name`, `resource_id`, `billing_currency`).
  3. Strictly causal (zero-leakage) temporal ML features using `shift(1)` prior to rolling windows:
     - DailyCost
     - PreviousDayCost
     - RollingAverage7D
     - RollingStd7D
     - CostChangePercent
     - CostChangeAbs
     - RollingZScore7D
     - DayOfWeek / IsWeekend
"""

from dataclasses import asdict, dataclass
import re

import numpy as np
import pandas as pd


ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")

ML_FEATURE_COLUMNS: tuple[str, ...] = (
    "DailyCost",
    "PreviousDayCost",
    "RollingAverage7D",
    "RollingStd7D",
    "CostChangePercent",
    "CostChangeAbs",
    "RollingZScore7D",
    "DayOfWeek",
    "IsWeekend",
    "HasPriorHistory",
)

ENTITY_KEY_COLUMNS: tuple[str, ...] = (
    "provider_name",
    "service_name",
    "resource_id",
    "billing_currency",
)


@dataclass(frozen=True)
class DataCleaningReport:
    """Audit metrics for cleaning billing records prior to ML feature creation."""

    raw_rows_in: int
    duplicates_dropped: int
    invalid_date_rows_dropped: int
    invalid_currency_rows_dropped: int
    invalid_cost_rows_dropped: int
    missing_resource_ids_filled: int
    daily_entity_rows_out: int
    distinct_entities: int
    currencies_detected: list[str]
    date_min: str
    date_max: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def clean_billing_records(df: pd.DataFrame) -> tuple[pd.DataFrame, DataCleaningReport]:
    """
    Validate and clean historical cloud billing rows before feature engineering.

    - Deduplicates on `source_record_id` (if present) or composite record key.
    - Drops invalid/missing dates, non-ISO currencies, and NaN/Inf/unexpected negative costs
      (preserving legitimate Credit/Adjustment rows if explicitly tagged).
    - Normalizes missing `resource_id` values to `'Unallocated'`.
    """
    if df.empty:
        raise ValueError("Input billing DataFrame is empty.")

    work = df.copy()
    raw_count = len(work)

    # 1. Deduplication
    if "source_record_id" in work.columns:
        before = len(work)
        work = work.drop_duplicates(subset=["source_record_id"], keep="first").copy()
        dup_dropped = before - len(work)
    else:
        dedup_cols = [c for c in ("billing_date", "provider_name", "service_name", "resource_id", "billing_currency", "effective_cost") if c in work.columns]
        before = len(work)
        work = work.drop_duplicates(subset=dedup_cols, keep="first").copy()
        dup_dropped = before - len(work)

    # 2. Missing resource/category handling
    work["provider_name"] = work["provider_name"].fillna("Unknown").astype(str).str.strip()
    work["service_name"] = work["service_name"].fillna("Unknown").astype(str).str.strip()
    res_series = work["resource_id"].replace("", pd.NA)
    missing_res = int(res_series.isna().sum())
    work["resource_id"] = res_series.fillna("Unallocated").astype(str).str.strip()

    # 3. Date parsing & filtering
    parsed_dates = pd.to_datetime(work["billing_date"], errors="coerce", utc=False)
    invalid_date_mask = parsed_dates.isna()
    invalid_dates = int(invalid_date_mask.sum())
    work = work.loc[~invalid_date_mask].copy()
    work["billing_date"] = parsed_dates.loc[~invalid_date_mask].dt.normalize()

    # 4. Currency normalization & consistency check
    work["billing_currency"] = work["billing_currency"].fillna("").astype(str).str.strip().str.upper()
    valid_curr_mask = work["billing_currency"].str.match(ISO_CURRENCY_RE)
    invalid_curr = int((~valid_curr_mask).sum())
    work = work.loc[valid_curr_mask].copy()

    # 5. Numeric cost validation (exclude NaN, Inf, non-numeric, and unexpected negative non-credit rows)
    numeric_costs = pd.to_numeric(work["effective_cost"], errors="coerce")
    finite_mask = numeric_costs.notna() & np.isfinite(numeric_costs.to_numpy(dtype="float64", na_value=np.nan))
    if "charge_category" in work.columns:
        is_credit = work["charge_category"].astype(str).str.strip().isin(["Credit", "Adjustment"])
        non_neg_or_credit = (numeric_costs >= 0.0) | is_credit
    else:
        non_neg_or_credit = numeric_costs >= 0.0

    valid_cost_mask = finite_mask & non_neg_or_credit
    invalid_costs = int((~valid_cost_mask).sum())
    work = work.loc[valid_cost_mask].copy()
    work["effective_cost"] = numeric_costs.loc[valid_cost_mask].astype("float64")

    if work.empty:
        raise ValueError("No valid billing records remain after cleaning.")

    # Aggregate to daily entity grain so multiple line items on the same day roll up cleanly
    daily = (
        work.groupby(["billing_date", *ENTITY_KEY_COLUMNS], as_index=False)["effective_cost"]
        .sum()
        .rename(columns={"effective_cost": "DailyCost"})
        .sort_values([*ENTITY_KEY_COLUMNS, "billing_date"])
        .reset_index(drop=True)
    )
    daily["DailyCost"] = daily["DailyCost"].round(6)

    report = DataCleaningReport(
        raw_rows_in=raw_count,
        duplicates_dropped=dup_dropped,
        invalid_date_rows_dropped=invalid_dates,
        invalid_currency_rows_dropped=invalid_curr,
        invalid_cost_rows_dropped=invalid_costs,
        missing_resource_ids_filled=missing_res,
        daily_entity_rows_out=len(daily),
        distinct_entities=int(daily[list(ENTITY_KEY_COLUMNS)].drop_duplicates().shape[0]),
        currencies_detected=sorted(daily["billing_currency"].unique().tolist()),
        date_min=daily["billing_date"].min().strftime("%Y-%m-%d"),
        date_max=daily["billing_date"].max().strftime("%Y-%m-%d"),
    )
    return daily, report


def build_causal_features(daily_df: pd.DataFrame) -> pd.DataFrame:
    """
    Engineer strictly causal (leakage-free) features per `(provider, service, resource, currency)`.

    Every rolling window uses `.shift(1)` prior to `.rolling(...)` so the current
    day's `DailyCost` and any future days NEVER leak into baseline statistics.
    First-day cold starts (where no prior day exists) use causal initialization
    with `HasPriorHistory = 0` rather than backfilling from future dates.
    """
    if daily_df.empty:
        raise ValueError("Cannot engineer features from an empty daily DataFrame.")

    df = daily_df.sort_values([*ENTITY_KEY_COLUMNS, "billing_date"]).reset_index(drop=True).copy()
    grouped = df.groupby(list(ENTITY_KEY_COLUMNS), sort=False)["DailyCost"]

    prior_cost = grouped.shift(1)
    rolling_avg_7d = grouped.transform(lambda s: s.shift(1).rolling(window=7, min_periods=1).mean())
    rolling_std_7d = grouped.transform(lambda s: s.shift(1).rolling(window=7, min_periods=2).std(ddof=0))

    df["HasPriorHistory"] = prior_cost.notna().astype("int64")

    # Causal cold-start imputation (never backfill from future days!)
    df["PreviousDayCost"] = prior_cost.fillna(df["DailyCost"]).round(6)
    df["RollingAverage7D"] = rolling_avg_7d.fillna(df["DailyCost"]).round(6)
    df["RollingStd7D"] = rolling_std_7d.fillna(0.0).round(6)

    df["CostChangeAbs"] = (df["DailyCost"] - df["PreviousDayCost"]).round(6)
    df["CostChangePercent"] = np.where(
        df["PreviousDayCost"] > 0.0,
        ((df["DailyCost"] - df["PreviousDayCost"]) / df["PreviousDayCost"]) * 100.0,
        0.0,
    ).round(4)

    df["RollingZScore7D"] = np.where(
        df["RollingStd7D"] > 0.0,
        (df["DailyCost"] - df["RollingAverage7D"]) / df["RollingStd7D"],
        0.0,
    ).round(4)

    df["DayOfWeek"] = df["billing_date"].dt.day_of_week.astype("int64")
    df["IsWeekend"] = (df["DayOfWeek"] >= 5).astype("int64")
    df["billing_date"] = df["billing_date"].dt.date

    ordered_cols = [
        "billing_date",
        *ENTITY_KEY_COLUMNS,
        *ML_FEATURE_COLUMNS,
    ]
    return df[ordered_cols].sort_values(["billing_date", *ENTITY_KEY_COLUMNS]).reset_index(drop=True)
