"""
FinOpsFlow: Chronological Train/Test Dataset Splitter & Parquet Exporter.

Splits engineered cloud spend features strictly by calendar date (`max(train_date) < min(test_date)`)
to prevent temporal data leakage and persists outputs as verified Snappy Parquet files
by reusing `processing.parquet_writer.write_parquet_file`.
"""

from dataclasses import asdict, dataclass
from datetime import date
import math
from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ENGINE_DIR = REPO_ROOT / "data-engine"
_de_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _de_str:
    if _de_str in sys.path:
        sys.path.remove(_de_str)
    sys.path.insert(0, _de_str)

from processing.parquet_writer import write_parquet_file  # noqa: E402


DEFAULT_ML_DATA_DIR = REPO_ROOT / "data" / "standardized" / "ml"


@dataclass(frozen=True)
class ChronologicalSplitResult:
    """Split DataFrames and verified Parquet export metadata."""

    train_df: pd.DataFrame
    test_df: pd.DataFrame
    cutoff_date: str
    train_date_range: tuple[str, str]
    test_date_range: tuple[str, str]
    train_rows: int
    test_rows: int
    full_parquet_path: str
    train_parquet_path: str
    test_parquet_path: str
    leakage_verified: bool

    def to_metadata_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload.pop("train_df", None)
        payload.pop("test_df", None)
        return payload


def split_chronologically(
    features_df: pd.DataFrame,
    train_ratio: float = 0.70,
    cutoff_date: str | date | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """
    Split features chronologically by unique `billing_date` with zero overlap.

    All rows with `billing_date <= cutoff` go to train; `billing_date > cutoff` go to test.
    """
    if features_df.empty:
        raise ValueError("Cannot split an empty feature DataFrame.")

    unique_dates = sorted(pd.to_datetime(features_df["billing_date"]).dt.date.unique())
    if len(unique_dates) < 2:
        raise ValueError("Need at least 2 distinct billing dates for chronological train/test split.")

    if cutoff_date is not None:
        cutoff = pd.to_datetime(cutoff_date).date()
    else:
        if not (0.1 <= train_ratio <= 0.95):
            raise ValueError(f"train_ratio must be between 0.1 and 0.95, got {train_ratio}")
        train_day_count = max(1, min(len(unique_dates) - 1, math.floor(len(unique_dates) * train_ratio)))
        cutoff = unique_dates[train_day_count - 1]

    dates_series = pd.to_datetime(features_df["billing_date"]).dt.date
    train_df = features_df.loc[dates_series <= cutoff].reset_index(drop=True).copy()
    test_df = features_df.loc[dates_series > cutoff].reset_index(drop=True).copy()

    if train_df.empty or test_df.empty:
        raise ValueError(
            f"Chronological cutoff '{cutoff}' produced an empty split "
            f"(train={len(train_df)}, test={len(test_df)})."
        )

    assert pd.to_datetime(train_df["billing_date"]).max() < pd.to_datetime(test_df["billing_date"]).min()
    return train_df, test_df, cutoff.isoformat()


def export_ml_datasets(
    features_df: pd.DataFrame,
    output_dir: str | Path = DEFAULT_ML_DATA_DIR,
    train_ratio: float = 0.70,
    cutoff_date: str | date | None = None,
) -> ChronologicalSplitResult:
    """Split chronologically and export full, train, and test feature sets as Snappy Parquet."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    train_df, test_df, cutoff_iso = split_chronologically(
        features_df, train_ratio=train_ratio, cutoff_date=cutoff_date
    )

    full_path = out_dir / "features_full.parquet"
    train_path = out_dir / "train_spend_features.parquet"
    test_path = out_dir / "test_spend_features.parquet"

    full_res = write_parquet_file(features_df, full_path, compression="snappy", verify=True)
    train_res = write_parquet_file(train_df, train_path, compression="snappy", verify=True)
    test_res = write_parquet_file(test_df, test_path, compression="snappy", verify=True)

    train_min = pd.to_datetime(train_df["billing_date"]).min().strftime("%Y-%m-%d")
    train_max = pd.to_datetime(train_df["billing_date"]).max().strftime("%Y-%m-%d")
    test_min = pd.to_datetime(test_df["billing_date"]).min().strftime("%Y-%m-%d")
    test_max = pd.to_datetime(test_df["billing_date"]).max().strftime("%Y-%m-%d")

    return ChronologicalSplitResult(
        train_df=train_df,
        test_df=test_df,
        cutoff_date=cutoff_iso,
        train_date_range=(train_min, train_max),
        test_date_range=(test_min, test_max),
        train_rows=train_res.rows_written,
        test_rows=test_res.rows_written,
        full_parquet_path=full_res.output_path,
        train_parquet_path=train_res.output_path,
        test_parquet_path=test_res.output_path,
        leakage_verified=(train_max < test_min and len(train_df) + len(test_df) == len(features_df)),
    )
