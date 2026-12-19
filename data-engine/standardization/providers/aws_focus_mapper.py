"""
FinOpsFlow — Day 10 (Tasks 1–5): AWS to FOCUS 1.0 Mapping Engine.

Transforms cleaned AWS billing Parquet records (`data/processed/aws_billing.parquet`)
into the standardized FOCUS 1.0 Parquet dataset (`data/standardized/aws/aws_focus.parquet`),
preserving source traceability (`x_SourceRecordId`, `x_SourceFile`), never fabricating
unavailable cost fields, and validating output against Day 9's FOCUS 1.0 validator.
"""

from dataclasses import asdict, dataclass
from decimal import Decimal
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
from standardization.schema.focus_schema import FOCUS_VERSION
from standardization.schema.schema_config import (
    dataframe_to_focus_arrow_table,
    normalize_currency_code,
    to_focus_decimal,
)
from standardization.validation.focus_validator import validate_focus_schema


DEFAULT_AWS_PROCESSED_PATH = Path("data/processed/aws_billing.parquet")
DEFAULT_AWS_STANDARDIZED_PATH = Path("data/standardized/aws/aws_focus.parquet")

AWS_CHARGE_CATEGORY_MAP: dict[str, str] = {
    "Usage": "Usage",
    "DiscountedUsage": "Usage",
    "SavingsPlanCoveredUsage": "Usage",
    "Tax": "Tax",
    "Credit": "Credit",
    "Refund": "Credit",
    "Fee": "Purchase",
    "RIFee": "Purchase",
    "SavingsPlanUpfrontFee": "Purchase",
    "SavingsPlanRecurringFee": "Purchase",
    "EdpDiscount": "Adjustment",
    "BundledDiscount": "Adjustment",
    "SavingsPlanNegation": "Adjustment",
}

AWS_SERVICE_CATEGORY_MAP: dict[str, str] = {
    "AmazonEC2": "Compute",
    "AWSLambda": "Compute",
    "AmazonECS": "Compute",
    "AmazonEKS": "Compute",
    "AmazonRDS": "Databases",
    "AmazonDynamoDB": "Databases",
    "AmazonS3": "Storage",
    "AmazonEBS": "Storage",
    "AmazonEFS": "Storage",
    "AmazonCloudFront": "Networking",
    "AmazonVPC": "Networking",
    "AWSSupport": "Other",
}

AWS_RESOURCE_TYPE_MAP: dict[str, str | None] = {
    "AmazonEC2": "EC2 Instance",
    "AmazonRDS": "RDS Database",
    "AmazonS3": "S3 Bucket",
    "AWSLambda": "Lambda Function",
    "AWSSupport": None,
}

# Field-level documentation included in every mapping audit report.
AWS_FIELD_MAPPING_SUMMARY: list[dict[str, str]] = [
    {"focus_column": "ProviderName", "source": "<constant>", "rule": "Constant 'AWS'", "status": "derived"},
    {"focus_column": "PublisherName", "source": "bill/BillingEntity | ProductCode", "rule": "'Amazon Web Services' for native AWS services", "status": "derived"},
    {"focus_column": "BillingAccountId", "source": "lineItem/UsageAccountId", "rule": "Direct string copy", "status": "direct"},
    {"focus_column": "BillingAccountName", "source": "bill/PayerAccountName (unavailable)", "rule": "Null when absent in source (never fabricated)", "status": "unavailable_null"},
    {"focus_column": "BillingPeriodStart", "source": "lineItem/UsageStartDate", "rule": "UTC month start derived from ChargePeriodStart", "status": "derived"},
    {"focus_column": "BillingPeriodEnd", "source": "lineItem/UsageStartDate", "rule": "Exclusive UTC next-month start", "status": "derived"},
    {"focus_column": "BillingCurrency", "source": "lineItem/CurrencyCode", "rule": "Direct ISO 4217 uppercase normalization", "status": "direct"},
    {"focus_column": "PricingCurrency", "source": "pricing/currency | lineItem/CurrencyCode", "rule": "Uses pricing/currency if present, else BillingCurrency", "status": "derived"},
    {"focus_column": "ChargePeriodStart", "source": "lineItem/UsageStartDate", "rule": "Direct UTC timestamp", "status": "direct"},
    {"focus_column": "ChargePeriodEnd", "source": "lineItem/UsageEndDate", "rule": "Direct UTC timestamp", "status": "direct"},
    {"focus_column": "ChargeCategory", "source": "lineItem/LineItemType", "rule": "Mapped via AWS_CHARGE_CATEGORY_MAP", "status": "derived"},
    {"focus_column": "ChargeDescription", "source": "ProductCode + lineItem/UsageType + LineItemType", "rule": "Formatted summary string", "status": "derived"},
    {"focus_column": "ServiceName", "source": "ProductCode", "rule": "Direct AWS service code", "status": "direct"},
    {"focus_column": "ServiceCategory", "source": "ProductCode", "rule": "Mapped to FOCUS 1.0 ServiceCategory taxonomy", "status": "derived"},
    {"focus_column": "ResourceId", "source": "lineItem/ResourceId", "rule": "Preserved ID/ARN; Day 5 'Unallocated' restored to null", "status": "direct_with_null_restore"},
    {"focus_column": "ResourceType", "source": "ProductCode", "rule": "Mapped via AWS_RESOURCE_TYPE_MAP (null for Tax/Support)", "status": "derived"},
    {"focus_column": "BilledCost", "source": "lineItem/UnblendedCost", "rule": "Fixed-point Decimal(18, 6) invoice charge", "status": "direct"},
    {"focus_column": "EffectiveCost", "source": "Amortized CUR col | lineItem/UnblendedCost", "rule": "Uses CUR amortized cost if present; equals BilledCost only when no commitments exist", "status": "derived"},
    {"focus_column": "ListCost", "source": "pricing/publicOnDemandCost (unavailable)", "rule": "Null when absent in source (never fabricated)", "status": "unavailable_null"},
    {"focus_column": "ContractedCost", "source": "lineItem/NetUnblendedCost (unavailable)", "rule": "Null when absent in source (never fabricated)", "status": "unavailable_null"},
    {"focus_column": "PricingQuantity", "source": "lineItem/UsageAmount", "rule": "Decimal(18, 6) for Usage/Purchase; null for Tax per FOCUS 1.0", "status": "derived"},
    {"focus_column": "PricingUnit", "source": "lineItem/UsageType", "rule": "Hours / GB-Month / Requests; null for Tax", "status": "derived"},
    {"focus_column": "ConsumedQuantity", "source": "lineItem/UsageAmount", "rule": "Decimal(18, 6) for Usage; null when ChargeCategory != Usage", "status": "derived"},
    {"focus_column": "ConsumedUnit", "source": "lineItem/UsageType", "rule": "Hours / GB / Requests; null when ChargeCategory != Usage", "status": "derived"},
    {"focus_column": "x_SourceRecordId", "source": "identity/LineItemId", "rule": "FOCUS x_ extension preserving exact CUR line item ID", "status": "traceability"},
    {"focus_column": "x_SourceFile", "source": "<source_path>", "rule": "FOCUS x_ extension preserving source Parquet filename", "status": "traceability"},
]


@dataclass(frozen=True)
class AwsFocusMappingReport:
    """Audit report summarizing AWS-to-FOCUS 1.0 transformation and validation."""

    focus_version: str
    provider_name: str
    source_file: str
    output_file: str
    source_records: int
    standardized_records: int
    record_counts_match: bool
    source_unblended_total: str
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


def _infer_aws_units(usage_type: str | None, charge_category: str) -> tuple[str | None, str | None]:
    """Derive (PricingUnit, ConsumedUnit) from AWS UsageType and ChargeCategory."""
    if charge_category == "Tax":
        return None, None

    text = str(usage_type or "")
    if "BoxUsage" in text or "InstanceUsage" in text:
        pricing_unit, consumed_unit = "Hours", "Hours"
    elif "TimedStorage" in text or "Storage" in text:
        pricing_unit, consumed_unit = "GB-Month", "GB"
    elif "Request" in text:
        pricing_unit, consumed_unit = "Requests", "Requests"
    else:
        pricing_unit, consumed_unit = "Units", "Units"

    if charge_category != "Usage":
        return pricing_unit, None
    return pricing_unit, consumed_unit


def map_aws_costs(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """
    Task 2: Map AWS cost fields into FOCUS 1.0 BilledCost, EffectiveCost, ListCost,
    ContractedCost, BillingCurrency, and PricingCurrency without fabricating missing data.
    """
    out = pd.DataFrame(index=df.index)
    out["BillingCurrency"] = [normalize_currency_code(v) for v in df["lineItem/CurrencyCode"]]

    if "pricing/currency" in df.columns:
        out["PricingCurrency"] = [normalize_currency_code(v) for v in df["pricing/currency"]]
    else:
        out["PricingCurrency"] = out["BillingCurrency"]

    out["BilledCost"] = [to_focus_decimal(v) for v in df["lineItem/UnblendedCost"]]

    # Never blindly assume UnblendedCost == EffectiveCost: prefer amortized CUR columns if present.
    amortized_col = next(
        (
            col
            for col in (
                "lineItem/NetAmortizedCost",
                "savingsPlan/SavingsPlanEffectiveCost",
                "reservation/EffectiveCost",
            )
            if col in df.columns
        ),
        None,
    )
    if amortized_col:
        out["EffectiveCost"] = [to_focus_decimal(v) for v in df[amortized_col]]
        effective_basis = f"derived_from:{amortized_col}"
    else:
        out["EffectiveCost"] = out["BilledCost"]
        effective_basis = "equals_billed_cost_no_commitments_in_source"

    if "pricing/publicOnDemandCost" in df.columns:
        out["ListCost"] = [to_focus_decimal(v) for v in df["pricing/publicOnDemandCost"]]
    else:
        out["ListCost"] = None

    if "lineItem/NetUnblendedCost" in df.columns:
        out["ContractedCost"] = [to_focus_decimal(v) for v in df["lineItem/NetUnblendedCost"]]
    else:
        out["ContractedCost"] = None

    return out, effective_basis


def map_aws_resources_and_services(df: pd.DataFrame, source_file_name: str) -> pd.DataFrame:
    """
    Task 3: Map AWS provider, publisher, billing account, service, resource,
    and source-record traceability fields into FOCUS 1.0 columns.
    """
    out = pd.DataFrame(index=df.index)
    out["ProviderName"] = "AWS"

    if "bill/BillingEntity" in df.columns:
        out["PublisherName"] = [
            "Amazon Web Services" if str(v).strip() == "AWS" else str(v).strip()
            for v in df["bill/BillingEntity"]
        ]
    else:
        out["PublisherName"] = "Amazon Web Services"

    out["BillingAccountId"] = df["lineItem/UsageAccountId"].astype("string").str.strip()
    out["BillingAccountName"] = (
        df["bill/PayerAccountName"].astype("string").str.strip()
        if "bill/PayerAccountName" in df.columns
        else None
    )

    out["ServiceName"] = df["ProductCode"].astype("string").str.strip()
    out["ServiceCategory"] = [
        AWS_SERVICE_CATEGORY_MAP.get(svc, "Other") for svc in out["ServiceName"]
    ]

    # Restore Day 5 'Unallocated' placeholder back to None so FOCUS ResourceId nullability stays true.
    raw_resources = df["lineItem/ResourceId"] if "lineItem/ResourceId" in df.columns else pd.Series([None] * len(df))
    out["ResourceId"] = [
        None if (v is None or pd.isna(v) or str(v).strip() in ("", "Unallocated")) else str(v).strip()
        for v in raw_resources
    ]
    out["ResourceType"] = [
        AWS_RESOURCE_TYPE_MAP.get(svc, "AWS Resource") if res_id is not None else None
        for svc, res_id in zip(out["ServiceName"], out["ResourceId"])
    ]

    # Traceability extensions allowed by FOCUS 1.0 (`x_` prefix)
    out["x_SourceRecordId"] = df["identity/LineItemId"].astype("string").str.strip()
    out["x_SourceFile"] = source_file_name
    return out


def map_aws_dates_and_usage(df: pd.DataFrame) -> pd.DataFrame:
    """
    Task 4: Map AWS billing periods, UTC charge timestamps, ChargeCategory,
    ChargeDescription, PricingQuantity/Unit, and ConsumedQuantity/Unit.
    """
    out = pd.DataFrame(index=df.index)

    charge_start = pd.to_datetime(df["lineItem/UsageStartDate"], utc=True, errors="raise")
    charge_end = pd.to_datetime(df["lineItem/UsageEndDate"], utc=True, errors="raise")
    out["ChargePeriodStart"] = charge_start
    out["ChargePeriodEnd"] = charge_end

    # Derive inclusive UTC month start & exclusive next-month start for BillingPeriod
    month_start = charge_start.dt.normalize() - pd.to_timedelta(charge_start.dt.day - 1, unit="D")
    month_end = month_start + pd.DateOffset(months=1)
    out["BillingPeriodStart"] = month_start
    out["BillingPeriodEnd"] = month_end

    line_types = (
        df["lineItem/LineItemType"].astype("string").str.strip()
        if "lineItem/LineItemType" in df.columns
        else pd.Series(["Usage"] * len(df), index=df.index)
    )
    out["ChargeCategory"] = [AWS_CHARGE_CATEGORY_MAP.get(lt, "Usage") for lt in line_types]

    usage_types = (
        df["lineItem/UsageType"].astype("string").str.strip()
        if "lineItem/UsageType" in df.columns
        else pd.Series(["Unspecified"] * len(df), index=df.index)
    )
    products = df["ProductCode"].astype("string").str.strip()
    out["ChargeDescription"] = [
        f"{prod}: {ut} ({lt})" for prod, ut, lt in zip(products, usage_types, line_types)
    ]

    pricing_qtys: list[Decimal | None] = []
    consumed_qtys: list[Decimal | None] = []
    pricing_units: list[str | None] = []
    consumed_units: list[str | None] = []

    for amt, ut, cat in zip(df["lineItem/UsageAmount"], usage_types, out["ChargeCategory"]):
        p_unit, c_unit = _infer_aws_units(ut, cat)
        dec_amt = to_focus_decimal(amt)

        pricing_qtys.append(None if cat == "Tax" else dec_amt)
        consumed_qtys.append(dec_amt if cat == "Usage" else None)
        pricing_units.append(p_unit)
        consumed_units.append(c_unit)

    out["PricingQuantity"] = pricing_qtys
    out["PricingUnit"] = pricing_units
    out["ConsumedQuantity"] = consumed_qtys
    out["ConsumedUnit"] = consumed_units
    return out


def transform_aws_to_focus_df(df: pd.DataFrame, source_file_name: str = "aws_billing.parquet") -> tuple[pd.DataFrame, str]:
    """Combine cost, resource/service, and date/usage mappings into one FOCUS DataFrame."""
    costs_df, effective_basis = map_aws_costs(df)
    res_svc_df = map_aws_resources_and_services(df, source_file_name=source_file_name)
    dates_usage_df = map_aws_dates_and_usage(df)

    combined = pd.concat([res_svc_df, dates_usage_df, costs_df], axis=1)
    ordered_cols = [
        "ProviderName",
        "PublisherName",
        "BillingAccountId",
        "BillingAccountName",
        "BillingPeriodStart",
        "BillingPeriodEnd",
        "BillingCurrency",
        "PricingCurrency",
        "ChargePeriodStart",
        "ChargePeriodEnd",
        "ChargeCategory",
        "ChargeDescription",
        "ServiceName",
        "ServiceCategory",
        "ResourceId",
        "ResourceType",
        "BilledCost",
        "EffectiveCost",
        "ListCost",
        "ContractedCost",
        "PricingQuantity",
        "PricingUnit",
        "ConsumedQuantity",
        "ConsumedUnit",
        "x_SourceRecordId",
        "x_SourceFile",
    ]
    return combined[ordered_cols], effective_basis


def standardize_aws_billing(
    input_path: str | Path = DEFAULT_AWS_PROCESSED_PATH,
    output_path: str | Path = DEFAULT_AWS_STANDARDIZED_PATH,
) -> AwsFocusMappingReport:
    """
    Task 5: Read processed AWS Parquet, transform to FOCUS 1.0, validate against
    Day 9's schema validator, write to `data/standardized/aws/`, and return audit report.
    """
    src_path = Path(input_path)
    out_path = Path(output_path)

    ingested = read_parquet_file(src_path)
    src_df = ingested.dataframe
    source_total = sum(
        (to_focus_decimal(v) or Decimal("0")) for v in src_df["lineItem/UnblendedCost"]
    )

    focus_df, effective_basis = transform_aws_to_focus_df(src_df, source_file_name=src_path.name)

    # Cast the 24 canonical FOCUS columns to exact Arrow decimal128/timestamp/string types,
    # then append x_ traceability columns cleanly.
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
            f"AWS FOCUS standardization failed schema validation: "
            f"{[e.message for e in val_report.errors]}"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(arrow_table, out_path, compression="snappy")

    # Round-trip verification on written Parquet file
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

    return AwsFocusMappingReport(
        focus_version=FOCUS_VERSION,
        provider_name="AWS",
        source_file=str(src_path),
        output_file=str(out_path),
        source_records=len(src_df),
        standardized_records=pq_meta.num_rows,
        record_counts_match=counts_match,
        source_unblended_total=f"{source_total:.2f}",
        focus_billed_total=f"{billed_total:.2f}",
        focus_effective_total=f"{effective_total:.2f}",
        financial_totals_match=totals_match,
        effective_cost_basis=effective_basis,
        parquet_size_bytes=out_path.stat().st_size,
        validation_report=val_report.to_dict(),
        field_mappings=AWS_FIELD_MAPPING_SUMMARY,
    )


def main() -> None:
    report = standardize_aws_billing()
    print(json.dumps(report.to_dict(), indent=2))


if __name__ == "__main__":
    main()
