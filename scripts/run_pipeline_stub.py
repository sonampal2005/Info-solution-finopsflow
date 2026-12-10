"""
DUMMY PLACEHOLDER — End-to-end pipeline runner stub.
Replace with real CLI entrypoint for ingestion -> FOCUS -> warehouse -> dbt -> ML.
"""

from src.ingestion import ingest_billing_file
from src.warehouse import query_monthly_spend_placeholder


def main() -> None:
    ingest_summary = ingest_billing_file("data/samples/sample_aws_cur.csv", "AWS")
    monthly = query_monthly_spend_placeholder()
    print("FinOpsFlow dummy pipeline:", ingest_summary, monthly)


if __name__ == "__main__":
    main()
