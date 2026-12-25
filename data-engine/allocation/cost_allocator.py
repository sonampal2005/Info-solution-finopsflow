"""
FinOpsFlow — Day 16 (Tasks 5, 6 & 7): Cost Allocation Engine & Reconciliation Validator.

Allocates standardized FOCUS 1.0 cloud billing costs across Business Units using
direct and proportional activity-based rules, preserves missing/unallocated spend
safely without dropping records, and reconciles allocated totals to 6 decimal places.
"""

from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_UP
import hashlib

import pandas as pd

from allocation.activity_loader import BusinessActivityBundle
from allocation.allocation_rules import (
    AllocationRule,
    AllocationStrategy,
    DEFAULT_ALLOCATION_RULES,
    resolve_allocation_rule,
)


DECIMAL_QUANT = Decimal("0.000001")


def _to_decimal_6(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value.quantize(DECIMAL_QUANT, rounding=ROUND_HALF_UP)
    return Decimal(str(value)).quantize(DECIMAL_QUANT, rounding=ROUND_HALF_UP)


def _split_decimal_proportionally(
    total: Decimal,
    ordered_weights: list[tuple[str, float]],
) -> list[tuple[str, float, Decimal]]:
    """
    Split `total` across `(target_name, weight)` pairs with exact Decimal reconciliation.

    Any sub-microunit remainder is assigned to the final slice so
    sum(slice_amounts) == total identically.
    """
    weight_sum = sum(Decimal(str(w)) for _, w in ordered_weights)
    if weight_sum <= Decimal("0"):
        raise ValueError("Total proportional weight must be strictly positive.")

    results: list[tuple[str, float, Decimal]] = []
    running = Decimal("0.000000")

    for idx, (target, raw_weight) in enumerate(ordered_weights):
        share_ratio = float(Decimal(str(raw_weight)) / weight_sum)
        if idx == len(ordered_weights) - 1:
            amount = (total - running).quantize(DECIMAL_QUANT, rounding=ROUND_HALF_UP)
        else:
            amount = (total * Decimal(str(raw_weight)) / weight_sum).quantize(
                DECIMAL_QUANT, rounding=ROUND_HALF_UP
            )
            running += amount
        results.append((target, round(share_ratio, 6), amount))

    return results


@dataclass(frozen=True)
class AllocationValidationReport:
    """Audit report validating allocated costs against original FOCUS spending."""

    validation_status: str
    source_billing_records: int
    allocated_rows: int
    original_billed_total: str
    allocated_billed_total: str
    billed_delta: str
    original_effective_total: str
    allocated_effective_total: str
    effective_delta: str
    totals_reconciled: bool
    direct_effective_cost: str
    shared_effective_cost: str
    unallocated_effective_cost: str
    unallocated_record_count: int
    missing_activity_dates: list[str]
    provider_currency_reconciliation: list[dict[str, object]]
    business_unit_breakdown: list[dict[str, object]]
    strategy_breakdown: list[dict[str, object]]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class AllocationResult:
    """Container holding allocated billing rows and their reconciliation report."""

    allocated_df: pd.DataFrame
    report: AllocationValidationReport


def allocate_cloud_costs(
    focus_df: pd.DataFrame,
    activity_bundle: BusinessActivityBundle,
    rules: tuple[AllocationRule, ...] = DEFAULT_ALLOCATION_RULES,
) -> AllocationResult:
    """
    Allocate each FOCUS billing line item across Business Units using direct attribution
    or proportional daily activity weights, with safe fallback for missing telemetry.
    """
    allocated_rows: list[dict[str, object]] = []
    missing_activity_dates: set[str] = set()

    for row in focus_df.itertuples(index=False):
        row_series = pd.Series(row._asdict())
        rule = resolve_allocation_rule(row_series, rules=rules)

        billed = _to_decimal_6(row.BilledCost)
        effective = _to_decimal_6(row.EffectiveCost)
        b_date = row.billing_date
        d_key = b_date.isoformat()
        resource_id = "Unallocated" if pd.isna(row.ResourceId) else str(row.ResourceId).strip()

        base = {
            "source_record_id": str(row.x_SourceRecordId),
            "billing_date": b_date,
            "billing_month": str(row.billing_month),
            "provider_name": str(row.ProviderName),
            "billing_account_id": str(row.BillingAccountId),
            "service_name": str(row.ServiceName),
            "service_category": str(row.ServiceCategory),
            "resource_id": resource_id,
            "billing_currency": str(row.BillingCurrency),
            "rule_id": rule.rule_id,
            "source_billed_cost": billed,
            "source_effective_cost": effective,
        }

        if rule.strategy == AllocationStrategy.DIRECT:
            alloc_id = hashlib.md5(f"{row.x_SourceRecordId}|{rule.target_business_unit}".encode()).hexdigest()
            allocated_rows.append(
                {
                    **base,
                    "allocation_id": alloc_id,
                    "business_unit": rule.target_business_unit,
                    "allocation_strategy": rule.strategy.value,
                    "allocation_driver": rule.driver_key,
                    "allocation_weight": 1.0,
                    "allocated_billed_cost": billed,
                    "allocated_effective_cost": effective,
                    "is_shared_cost": False,
                    "is_unallocated": False,
                }
            )
            continue

        if rule.strategy == AllocationStrategy.PROPORTIONAL_ACTIVITY:
            driver_by_date = activity_bundle.daily_driver_weights.get(rule.driver_key or "", {})
            day_weights = driver_by_date.get(d_key, {})
            ordered = sorted((bu, w) for bu, w in day_weights.items() if w > 0.0)

            if not ordered:
                missing_activity_dates.add(d_key)
                alloc_id = hashlib.md5(f"{row.x_SourceRecordId}|Unallocated".encode()).hexdigest()
                allocated_rows.append(
                    {
                        **base,
                        "allocation_id": alloc_id,
                        "business_unit": "Unallocated",
                        "allocation_strategy": "unallocated_missing_activity",
                        "allocation_driver": f"{rule.driver_key}:missing",
                        "allocation_weight": 1.0,
                        "allocated_billed_cost": billed,
                        "allocated_effective_cost": effective,
                        "is_shared_cost": True,
                        "is_unallocated": True,
                    }
                )
                continue

            billed_splits = _split_decimal_proportionally(billed, ordered)
            eff_splits = _split_decimal_proportionally(effective, ordered)

            for (bu, weight, b_amt), (_, _, e_amt) in zip(billed_splits, eff_splits):
                alloc_id = hashlib.md5(f"{row.x_SourceRecordId}|{bu}".encode()).hexdigest()
                allocated_rows.append(
                    {
                        **base,
                        "allocation_id": alloc_id,
                        "business_unit": bu,
                        "allocation_strategy": rule.strategy.value,
                        "allocation_driver": rule.driver_key,
                        "allocation_weight": weight,
                        "allocated_billed_cost": b_amt,
                        "allocated_effective_cost": e_amt,
                        "is_shared_cost": True,
                        "is_unallocated": False,
                    }
                )
            continue

        # Fallback: EVEN_SPLIT or UNALLOCATED rule
        alloc_id = hashlib.md5(f"{row.x_SourceRecordId}|Unallocated".encode()).hexdigest()
        allocated_rows.append(
            {
                **base,
                "allocation_id": alloc_id,
                "business_unit": rule.target_business_unit or "Unallocated",
                "allocation_strategy": rule.strategy.value,
                "allocation_driver": rule.driver_key or "none",
                "allocation_weight": 1.0,
                "allocated_billed_cost": billed,
                "allocated_effective_cost": effective,
                "is_shared_cost": False,
                "is_unallocated": True,
            }
        )

    allocated_df = pd.DataFrame(allocated_rows)
    report = validate_allocation_totals(
        focus_df=focus_df,
        allocated_df=allocated_df,
        missing_activity_dates=sorted(missing_activity_dates),
    )
    return AllocationResult(allocated_df=allocated_df, report=report)


def validate_allocation_totals(
    focus_df: pd.DataFrame,
    allocated_df: pd.DataFrame,
    missing_activity_dates: list[str] | None = None,
) -> AllocationValidationReport:
    """Validate that allocated costs reconcile identically with original FOCUS cloud spending."""
    orig_billed = sum((_to_decimal_6(v) for v in focus_df["BilledCost"]), Decimal("0.000000"))
    orig_eff = sum((_to_decimal_6(v) for v in focus_df["EffectiveCost"]), Decimal("0.000000"))

    alloc_billed = sum(
        (_to_decimal_6(v) for v in allocated_df["allocated_billed_cost"]), Decimal("0.000000")
    )
    alloc_eff = sum(
        (_to_decimal_6(v) for v in allocated_df["allocated_effective_cost"]), Decimal("0.000000")
    )

    billed_delta = alloc_billed - orig_billed
    eff_delta = alloc_eff - orig_eff

    direct_eff = sum(
        (
            _to_decimal_6(r.allocated_effective_cost)
            for r in allocated_df.itertuples(index=False)
            if not r.is_shared_cost and not r.is_unallocated
        ),
        Decimal("0.000000"),
    )
    shared_eff = sum(
        (
            _to_decimal_6(r.allocated_effective_cost)
            for r in allocated_df.itertuples(index=False)
            if r.is_shared_cost and not r.is_unallocated
        ),
        Decimal("0.000000"),
    )
    unalloc_rows = allocated_df[allocated_df["is_unallocated"]]
    unalloc_eff = sum(
        (_to_decimal_6(v) for v in unalloc_rows["allocated_effective_cost"]),
        Decimal("0.000000"),
    )

    # Per provider + currency parity check
    provider_checks: list[dict[str, object]] = []
    all_groups_match = True
    for (prov, curr), grp in focus_df.groupby(["ProviderName", "BillingCurrency"], sort=True):
        expected = sum((_to_decimal_6(v) for v in grp["EffectiveCost"]), Decimal("0.000000"))
        sub_alloc = allocated_df[
            (allocated_df["provider_name"] == prov) & (allocated_df["billing_currency"] == curr)
        ]
        actual = sum(
            (_to_decimal_6(v) for v in sub_alloc["allocated_effective_cost"]), Decimal("0.000000")
        )
        matched = expected == actual
        if not matched:
            all_groups_match = False
        provider_checks.append(
            {
                "provider_name": prov,
                "billing_currency": curr,
                "original_effective_cost": str(expected.quantize(Decimal("0.01"))),
                "allocated_effective_cost": str(actual.quantize(Decimal("0.01"))),
                "reconciled": matched,
            }
        )

    bu_breakdown: list[dict[str, object]] = []
    for (bu, curr), grp in allocated_df.groupby(["business_unit", "billing_currency"], sort=False):
        bu_eff = sum((_to_decimal_6(v) for v in grp["allocated_effective_cost"]), Decimal("0.000000"))
        share_pct = float(round((bu_eff / alloc_eff) * Decimal("100"), 2)) if alloc_eff > 0 else 0.0
        bu_breakdown.append(
            {
                "business_unit": bu,
                "billing_currency": curr,
                "allocated_rows": int(len(grp)),
                "effective_cost": str(bu_eff.quantize(Decimal("0.01"))),
                "share_pct": share_pct,
            }
        )
    bu_breakdown.sort(key=lambda item: Decimal(item["effective_cost"]), reverse=True)

    strat_breakdown: list[dict[str, object]] = []
    for (strat, curr), grp in allocated_df.groupby(["allocation_strategy", "billing_currency"], sort=True):
        s_eff = sum((_to_decimal_6(v) for v in grp["allocated_effective_cost"]), Decimal("0.000000"))
        strat_breakdown.append(
            {
                "allocation_strategy": strat,
                "billing_currency": curr,
                "allocated_rows": int(len(grp)),
                "effective_cost": str(s_eff.quantize(Decimal("0.01"))),
            }
        )

    reconciled = (
        billed_delta == Decimal("0.000000")
        and eff_delta == Decimal("0.000000")
        and all_groups_match
        and (direct_eff + shared_eff + unalloc_eff == orig_eff)
    )

    if not reconciled:
        status = "failed"
    elif missing_activity_dates or len(unalloc_rows) > 0:
        status = "passed_with_unallocated"
    else:
        status = "passed"

    return AllocationValidationReport(
        validation_status=status,
        source_billing_records=int(len(focus_df)),
        allocated_rows=int(len(allocated_df)),
        original_billed_total=str(orig_billed.quantize(Decimal("0.01"))),
        allocated_billed_total=str(alloc_billed.quantize(Decimal("0.01"))),
        billed_delta=str(billed_delta),
        original_effective_total=str(orig_eff.quantize(Decimal("0.01"))),
        allocated_effective_total=str(alloc_eff.quantize(Decimal("0.01"))),
        effective_delta=str(eff_delta),
        totals_reconciled=reconciled,
        direct_effective_cost=str(direct_eff.quantize(Decimal("0.01"))),
        shared_effective_cost=str(shared_eff.quantize(Decimal("0.01"))),
        unallocated_effective_cost=str(unalloc_eff.quantize(Decimal("0.01"))),
        unallocated_record_count=int(len(unalloc_rows)),
        missing_activity_dates=list(missing_activity_dates or []),
        provider_currency_reconciliation=provider_checks,
        business_unit_breakdown=bu_breakdown,
        strategy_breakdown=strat_breakdown,
    )
