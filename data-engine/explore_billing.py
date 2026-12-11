"""
FinOpsFlow — Day 2 (Task 4): Exploratory Data Analysis of Raw Billing CSVs.

Inspects both synthetic AWS CUR and Azure Billing datasets using Pandas:
  - Row/column shape and column names
  - Data types (dtypes)
  - First 5 records
  - Basic numeric summary statistics and total cost
  - Missing value counts per column
"""

from pathlib import Path
import pandas as pd


DATASETS = [
    ("AWS Billing (CUR)", Path("data/raw/aws_billing.csv"), "lineItem/UnblendedCost"),
    ("Azure Billing (Export)", Path("data/raw/azure_billing.csv"), "CostInBillingCurrency"),
]


def inspect_dataset(name: str, file_path: Path, cost_col: str) -> None:
    """Load a billing CSV and print standard exploratory diagnostics."""
    if not file_path.exists():
        raise FileNotFoundError(f"Expected dataset not found: {file_path}")

    df = pd.read_csv(file_path)

    print("=" * 80)
    print(f"DATASET: {name} ({file_path})")
    print(f"Shape: {df.shape[0]} rows x {df.shape[1]} columns")

    print("\n--- Column Names ---")
    for idx, col in enumerate(df.columns, start=1):
        print(f"  {idx:2d}. {col}")

    print("\n--- Data Types (dtypes) ---")
    print(df.dtypes.to_string())

    print("\n--- First 5 Records ---")
    print(df.head(5).to_string(index=False))

    print("\n--- Basic Numeric Statistics ---")
    print(df.describe().round(2).to_string())

    total_cost = df[cost_col].sum()
    print(f"\nTotal '{cost_col}': {total_cost:,.2f}")

    print("\n--- Missing Values per Column ---")
    missing = df.isna().sum()
    missing_nonzero = missing[missing > 0]
    if missing_nonzero.empty:
        print("  None (0 missing values)")
    else:
        print(missing.to_string())


def main() -> None:
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 140)

    for name, path, cost_col in DATASETS:
        inspect_dataset(name, path, cost_col)

    print("=" * 80)


if __name__ == "__main__":
    main()
