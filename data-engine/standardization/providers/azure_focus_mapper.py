"""
FinOpsFlow — Day 11: Azure to FOCUS 1.0 Mapping Engine.

Task 2 (Cost Mapping): Maps Azure Cost Management billing & pricing fields
into FOCUS 1.0 `BilledCost`, `EffectiveCost`, `ListCost`, `ContractedCost`,
`BillingCurrency`, and `PricingCurrency` using Day 9 precision rules and
never fabricating unavailable rate-card fields.
"""

from dataclasses import asdict, dataclass
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

DATA_ENGINE_DIR = Path(__file__).resolve().parents[2]
if str(DATA_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(DATA_ENGINE_DIR))

from ingestion.parquet_reader import inspect_parquet_metadata, read_parquet_file
from standardization.schema.focus_schema import FOCUS_VERSION, get_focus_column_names
from standardization.schema.schema_config import (
    dataframe_to_focus_arrow_table,
    normalize_currency_code,
    to_focus_decimal,
)
from standardization.validation.focus_validator import validate_focus_schema


DEFAULT_AZURE_PROCESSED_PATH = Path("data/processed/azure_billing.parquet")
DEFAULT_AZURE_STANDARDIZED_PATH = Path("data/standardized/azure/azure_focus.parquet")

AZURE_SERVICE_CATEGORY_MAP: dict[str, str] = {
    "Virtual Machines": "Compute",
    "Azure App Service": "Web",
    "Azure Kubernetes Service": "Compute",
    "Azure Functions": "Compute",
    "SQL Database": "Databases",
    "Azure Cosmos DB": "Databases",
    "Storage": "Storage",
    "Bandwidth": "Networking",
    "Virtual Network": "Networking",
    "Load Balancer": "Networking",
}

AZURE_RESOURCE_TYPE_MAP: dict[str, str] = {
    "Virtual Machines": "Virtual Machine",
    "SQL Database": "SQL Database",
    "Storage": "Storage Account",
    "Azure App Service": "App Service Plan",
    "Bandwidth": "Network Egress",
}

AZURE_CHARGE_CATEGORY_MAP: dict[str, str] = {
    "Usage": "Usage",
    "Purchase": "Purchase",
    "Tax": "Tax",
    "Credit": "Credit",
    "Refund": "Credit",
    "Adjustment": "Adjustment",
}

AZURE_UNIT_MAP: dict[str, tuple[str, str]] = {
    "1 Hour": ("Hours", "Hours"),
    "1 GB/Month": ("GB-Month", "GB"),
    "1 GB": ("GB", "GB"),
}

AZURE_FIELD_MAPPING_SUMMARY: list[dict[str, str]] = [
    {"focus_column": "ProviderName", "source": "<constant>", "rule": "Constant 'Azure'", "status": "derived"},
    {"focus_column": "PublisherName", "source": "PublisherName | ConsumedService", "rule": "'Microsoft' for native Microsoft.* providers", "status": "derived"},
    {"focus_column": "BillingAccountId", "source": "SubscriptionId", "rule": "Direct subscription ID copy", "status": "direct"},
    {"focus_column": "BillingAccountName", "source": "SubscriptionName (unavailable)", "rule": "Null when absent in source (never fabricated)", "status": "unavailable_null"},
    {"focus_column": "BillingPeriodStart", "source": "Date", "rule": "Inclusive UTC month start derived from Date", "status": "derived"},
    {"focus_column": "BillingPeriodEnd", "source": "Date", "rule": "Exclusive UTC next-month start", "status": "derived"},
    {"focus_column": "BillingCurrency", "source": "BillingCurrency", "rule": "Direct ISO 4217 uppercase normalization", "status": "direct"},
    {"focus_column": "PricingCurrency", "source": "PricingCurrency | BillingCurrency", "rule": "Uses PricingCurrency if present, else BillingCurrency", "status": "derived"},
    {"focus_column": "ChargePeriodStart", "source": "Date", "rule": "Direct UTC midnight timestamp", "status": "direct"},
    {"focus_column": "ChargePeriodEnd", "source": "Date", "rule": "Exclusive UTC day end (Date + 1 day)", "status": "derived"},
    {"focus_column": "ChargeCategory", "source": "ChargeType | Usage rule", "rule": "Mapped via AZURE_CHARGE_CATEGORY_MAP; defaults to 'Usage'", "status": "derived"},
    {"focus_column": "ChargeDescription", "source": "MeterCategory + MeterName + ResourceGroup", "rule": "Formatted summary string", "status": "derived"},
    {"focus_column": "ServiceName", "source": "MeterCategory", "rule": "Direct Azure service category name", "status": "direct"},
    {"focus_column": "ServiceCategory", "source": "MeterCategory", "rule": "Mapped to FOCUS 1.0 ServiceCategory taxonomy", "status": "derived"},
    {"focus_column": "ResourceId", "source": "ResourceId", "rule": "Preserved ARM URI; Day 5 'Unallocated' restored to null", "status": "direct_with_null_restore"},
    {"focus_column": "ResourceType", "source": "MeterCategory", "rule": "Mapped via AZURE_RESOURCE_TYPE_MAP (null when ResourceId is null)", "status": "derived"},
    {"focus_column": "BilledCost", "source": "CostInBillingCurrency", "rule": "Fixed-point Decimal(18, 6) invoice charge", "status": "direct"},
    {"focus_column": "EffectiveCost", "source": "AmortizedCost | EffectivePrice*Quantity | CostInBillingCurrency", "rule": "Uses amortized cost if present; equals BilledCost when no amortization columns exist", "status": "derived"},
    {"focus_column": "ListCost", "source": "PayGPrice * Quantity (unavailable)", "rule": "Null when absent in source (never fabricated)", "status": "unavailable_null"},
    {"focus_column": "ContractedCost", "source": "UnitPrice * Quantity (unavailable)", "rule": "Null when absent in source (never fabricated)", "status": "unavailable_null"},
    {"focus_column": "PricingQuantity", "source": "Quantity", "rule": "Decimal(18, 6) for Usage/Purchase; null for Tax", "status": "derived"},
    {"focus_column": "PricingUnit", "source": "UnitOfMeasure", "rule": "Normalized ('1 Hour'->'Hours', '1 GB/Month'->'GB-Month', '1 GB'->'GB')", "status": "derived"},
    {"focus_column": "ConsumedQuantity", "source": "Quantity", "rule": "Decimal(18, 6) for Usage; null when ChargeCategory != Usage", "status": "derived"},
    {"focus_column": "ConsumedUnit", "source": "UnitOfMeasure", "rule": "Normalized ('1 Hour'->'Hours', '1 GB/Month'->'GB', '1 GB'->'GB')", "status": "derived"},
    {"focus_column": "x_SourceRecordId", "source": "Date+SubscriptionId+MeterCategory+MeterName+row", "rule": "Deterministic SHA-1 key matching AWS's x_SourceRecordId column", "status": "traceability"},
    {"focus_column": "x_SourceFile", "source": "<source_path>", "rule": "FOCUS x_ extension preserving source Parquet filename", "status": "traceability"},
]


@dataclass(frozen=True)
class AzureFocusMappingReport:
    """Audit report summarizing Azure-to-FOCUS 1.0 transformation and validation."""

    focus_version: str
    provider_name: str
    source_file: str
    output_file: str
    source_records: int
    standardized_records: int
    record_counts_match: bool
    source_cost_total: str
    focus_billed_total: str
    focus_effective_total: str
    financial_totals_match: bool
    effective_cost_basis: str
    parquet_size_bytes: int
    validation_report: dict[str, Any]
    field_mappings: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to a JSON-friendly dictionary."""
        return asdict(self)


def _multiply_price_by_quantity(
    df: pd.DataFrame,
    price_col: str,
    qty_col: str = "Quantity",
) -> list[Decimal | None]:
    """Compute Decimal(price * quantity) quantized to 6 decimal places."""
    results: list[Decimal | None] = []
    for price_val, qty_val in zip(df[price_col], df[qty_col]):
        price_dec = to_focus_decimal(price_val)
        qty_dec = to_focus_decimal(qty_val)
        if price_dec is None or qty_dec is None:
            results.append(None)
        else:
            results.append(to_focus_decimal(price_dec * qty_dec))
    return results


def map_azure_costs(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """
    Task 2: Map Azure Cost Management financial fields into FOCUS 1.0 cost columns.

    Azure billing semantics:
      - `CostInBillingCurrency` (Actual Cost) -> `BilledCost`
      - `AmortizedCost` (or `EffectivePrice * Quantity` when amortized) -> `EffectiveCost`;
        if no commitment amortization columns exist, falls back explicitly to `BilledCost`.
      - `PayGPrice * Quantity` -> `ListCost` (else None; never fabricated)
      - `UnitPrice * Quantity` -> `ContractedCost` (else None; never fabricated)
      - `PricingCurrency` column if present, else `BillingCurrency`.
    """
    out = pd.DataFrame(index=df.index)
    out["BillingCurrency"] = [normalize_currency_code(v) for v in df["BillingCurrency"]]

    if "PricingCurrency" in df.columns:
        out["PricingCurrency"] = [normalize_currency_code(v) for v in df["PricingCurrency"]]
    else:
        out["PricingCurrency"] = out["BillingCurrency"]

    out["BilledCost"] = [to_focus_decimal(v) for v in df["CostInBillingCurrency"]]

    if "AmortizedCost" in df.columns:
        out["EffectiveCost"] = [to_focus_decimal(v) for v in df["AmortizedCost"]]
        effective_basis = "derived_from:AmortizedCost"
    elif "EffectivePrice" in df.columns and "Quantity" in df.columns:
        out["EffectiveCost"] = _multiply_price_by_quantity(df, "EffectivePrice")
        effective_basis = "derived_from:EffectivePrice*Quantity"
    else:
        out["EffectiveCost"] = out["BilledCost"]
        effective_basis = "equals_billed_cost_no_amortization_cols_in_source"

    if "PayGPrice" in df.columns and "Quantity" in df.columns:
        out["ListCost"] = _multiply_price_by_quantity(df, "PayGPrice")
    else:
        out["ListCost"] = None

    if "UnitPrice" in df.columns and "Quantity" in df.columns:
        out["ContractedCost"] = _multiply_price_by_quantity(df, "UnitPrice")
    else:
        out["ContractedCost"] = None

    return out, effective_basis


def map_azure_resources_and_services(
    df: pd.DataFrame,
    source_file_name: str = "azure_billing.parquet",
) -> pd.DataFrame:
    """
    Task 3: Map Azure provider, publisher, billing account, service, resource,
    and deterministic source traceability fields into FOCUS 1.0 columns.
    """
    out = pd.DataFrame(index=df.index)
    out["ProviderName"] = "Azure"

    if "PublisherName" in df.columns:
        out["PublisherName"] = df["PublisherName"].astype("string").str.strip()
    elif "ConsumedService" in df.columns:
        out["PublisherName"] = [
            "Microsoft" if str(svc).strip().startswith("Microsoft.") else str(svc).strip()
            for svc in df["ConsumedService"]
        ]
    else:
        out["PublisherName"] = "Microsoft"

    out["BillingAccountId"] = df["SubscriptionId"].astype("string").str.strip()
    out["BillingAccountName"] = (
        df["SubscriptionName"].astype("string").str.strip()
        if "SubscriptionName" in df.columns
        else None
    )

    out["ServiceName"] = df["MeterCategory"].astype("string").str.strip()
    out["ServiceCategory"] = [
        AZURE_SERVICE_CATEGORY_MAP.get(svc, "Other") for svc in out["ServiceName"]
    ]

    # Restore Day 5 'Unallocated' sentinel back to None for FOCUS nullability compliance.
    raw_resources = df["ResourceId"] if "ResourceId" in df.columns else pd.Series([None] * len(df))
    out["ResourceId"] = [
        None if (v is None or pd.isna(v) or str(v).strip() in ("", "Unallocated")) else str(v).strip()
        for v in raw_resources
    ]
    out["ResourceType"] = [
        AZURE_RESOURCE_TYPE_MAP.get(svc, "Azure Resource") if pd.notna(res_id) else None
        for svc, res_id in zip(out["ServiceName"], out["ResourceId"])
    ]

    # Deterministic traceability key matching AWS's x_SourceRecordId column.
    record_ids: list[str] = []
    for row_num, idx in enumerate(df.index, start=1):
        raw_sig = (
            f"{df.at[idx, 'Date']}|{df.at[idx, 'SubscriptionId']}|"
            f"{df.at[idx, 'MeterCategory']}|{df.at[idx, 'MeterName']}|{row_num}"
        )
        short_hash = hashlib.sha1(raw_sig.encode("utf-8")).hexdigest()[:10]
        record_ids.append(f"az-li-{row_num:05d}-{short_hash}")

    out["x_SourceRecordId"] = record_ids
    out["x_SourceFile"] = source_file_name
    return out


def _infer_azure_units(unit_of_measure: str | None, charge_category: str) -> tuple[str | None, str | None]:
    """Normalize Azure UnitOfMeasure strings into FOCUS (PricingUnit, ConsumedUnit)."""
    if charge_category == "Tax":
        return None, None

    raw_unit = str(unit_of_measure or "").strip()
    pricing_unit, consumed_unit = AZURE_UNIT_MAP.get(
        raw_unit, (raw_unit or "Units", raw_unit or "Units")
    )
    if charge_category != "Usage":
        return pricing_unit, None
    return pricing_unit, consumed_unit


def map_azure_dates_and_usage(df: pd.DataFrame) -> pd.DataFrame:
    """
    Task 4: Map Azure daily dates into UTC BillingPeriod & ChargePeriod timestamps,
    derive ChargeCategory/ChargeDescription, and normalize Quantity & UnitOfMeasure.
    """
    out = pd.DataFrame(index=df.index)

    charge_start = pd.to_datetime(df["Date"], utc=True, errors="raise").dt.normalize()
    charge_end = charge_start + pd.Timedelta(days=1)
    out["ChargePeriodStart"] = charge_start
    out["ChargePeriodEnd"] = charge_end

    month_start = charge_start - pd.to_timedelta(charge_start.dt.day - 1, unit="D")
    month_end = month_start + pd.DateOffset(months=1)
    out["BillingPeriodStart"] = month_start
    out["BillingPeriodEnd"] = month_end

    if "ChargeType" in df.columns:
        raw_charge_types = df["ChargeType"].astype("string").str.strip()
        out["ChargeCategory"] = [AZURE_CHARGE_CATEGORY_MAP.get(ct, "Usage") for ct in raw_charge_types]
    else:
        out["ChargeCategory"] = "Usage"

    categories = df["MeterCategory"].astype("string").str.strip()
    meters = (
        df["MeterName"].astype("string").str.strip()
        if "MeterName" in df.columns
        else pd.Series(["Unspecified"] * len(df), index=df.index)
    )
    groups = (
        df["ResourceGroup"].astype("string").str.strip()
        if "ResourceGroup" in df.columns
        else pd.Series(["Unassigned"] * len(df), index=df.index)
    )
    out["ChargeDescription"] = [
        f"{cat}: {meter} ({rg})" for cat, meter, rg in zip(categories, meters, groups)
    ]

    units = (
        df["UnitOfMeasure"].astype("string").str.strip()
        if "UnitOfMeasure" in df.columns
        else pd.Series(["Units"] * len(df), index=df.index)
    )

    pricing_qtys: list[Decimal | None] = []
    consumed_qtys: list[Decimal | None] = []
    pricing_units: list[str | None] = []
    consumed_units: list[str | None] = []

    for qty, uom, charge_cat in zip(df["Quantity"], units, out["ChargeCategory"]):
        p_unit, c_unit = _infer_azure_units(uom, charge_cat)
        dec_qty = to_focus_decimal(qty)
        pricing_qtys.append(None if charge_cat == "Tax" else dec_qty)
        consumed_qtys.append(dec_qty if charge_cat == "Usage" else None)
        pricing_units.append(p_unit)
        consumed_units.append(c_unit)

    out["PricingQuantity"] = pricing_qtys
    out["PricingUnit"] = pricing_units
    out["ConsumedQuantity"] = consumed_qtys
    out["ConsumedUnit"] = consumed_units
    return out


def transform_azure_to_focus_df(
    df: pd.DataFrame,
    source_file_name: str = "azure_billing.parquet",
) -> tuple[pd.DataFrame, str]:
    """Combine Azure cost, resource/service, and date/usage mappings into one FOCUS DataFrame."""
    costs_df, effective_basis = map_azure_costs(df)
    res_svc_df = map_azure_resources_and_services(df, source_file_name=source_file_name)
    dates_usage_df = map_azure_dates_and_usage(df)

    combined = pd.concat([res_svc_df, dates_usage_df, costs_df], axis=1)
    ordered_cols = [*get_focus_column_names(), "x_SourceRecordId", "x_SourceFile"]
    return combined[ordered_cols], effective_basis


def standardize_azure_billing(
    input_path: str | Path = DEFAULT_AZURE_PROCESSED_PATH,
    output_path: str | Path = DEFAULT_AZURE_STANDARDIZED_PATH,
) -> AzureFocusMappingReport:
    """
    Task 5: Read processed Azure Parquet, transform to the shared FOCUS 1.0 schema,
    validate via Day 9's validator, write to `data/standardized/azure/`, and reconcile.
    """
    src_path = Path(input_path)
    out_path = Path(output_path)

    ingested = read_parquet_file(src_path)
    src_df = ingested.dataframe
    source_total = sum(
        (to_focus_decimal(v) or Decimal("0")) for v in src_df["CostInBillingCurrency"]
    )

    focus_df, effective_basis = transform_azure_to_focus_df(src_df, source_file_name=src_path.name)

    arrow_table = dataframe_to_focus_arrow_table(focus_df)
    arrow_table = arrow_table.append_column(
        pa.field("x_SourceRecordId", pa.string(), nullable=False),
        pa.array(focus_df["x_SourceRecordId"].astype(str).tolist(), type=pa.string()),
    )
    arrow_table = arrow_table.append_column(
        pa.field("x_SourceFile", pa.string(), nullable=False),
        pa.array(focus_df["x_SourceFile"].astype(str).tolist(), type=pa.string()),
    )

    val_report = validate_focus_schema(arrow_table)
    if not val_report.is_valid:
        raise ValueError(
            f"Azure FOCUS standardization failed schema validation: "
            f"{[e.message for e in val_report.errors]}"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(arrow_table, out_path, compression="snappy")

    pq_meta = inspect_parquet_metadata(out_path)
    readback = read_parquet_file(out_path).dataframe
    billed_total = sum((to_focus_decimal(v) or Decimal("0")) for v in readback["BilledCost"])
    effective_total = sum((to_focus_decimal(v) or Decimal("0")) for v in readback["EffectiveCost"])

    counts_match = pq_meta.num_rows == len(src_df)
    totals_match = (billed_total == source_total) and (effective_total == source_total)
    if not counts_match or not totals_match:
        raise ValueError(
            f"Reconciliation mismatch: rows {pq_meta.num_rows} vs {len(src_df)}, "
            f"costs {billed_total}/{effective_total} vs {source_total}"
        )

    return AzureFocusMappingReport(
        focus_version=FOCUS_VERSION,
        provider_name="Azure",
        source_file=str(src_path),
        output_file=str(out_path),
        source_records=len(src_df),
        standardized_records=pq_meta.num_rows,
        record_counts_match=counts_match,
        source_cost_total=f"{source_total:.2f}",
        focus_billed_total=f"{billed_total:.2f}",
        focus_effective_total=f"{effective_total:.2f}",
        financial_totals_match=totals_match,
        effective_cost_basis=effective_basis,
        parquet_size_bytes=out_path.stat().st_size,
        validation_report=val_report.to_dict(),
        field_mappings=AZURE_FIELD_MAPPING_SUMMARY,
    )


def main() -> None:
    report = standardize_azure_billing()
    print(json.dumps(report.to_dict(), indent=2))


if __name__ == "__main__":
    main()
