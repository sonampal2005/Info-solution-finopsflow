import React from "react";
import { Calendar, Cloud, Layers, TrendingUp } from "lucide-react";
import SummaryCard from "../components/common/SummaryCard";
import DataTable from "../components/common/DataTable";
import SpendTrendChart from "../components/charts/SpendTrendChart";
import CategoryBreakdownChart from "../components/charts/CategoryBreakdownChart";
import { formatCurrency, formatInteger, formatPercent } from "../utils/formatters";

export default function CloudSpendingPage({
  filteredDailySpend,
  serviceSpend,
  categorySpend,
  accountSpend,
  providerFilter,
  granularity = "daily",
}) {
  const periodRows = filteredDailySpend.map((d) => ({
    ...d,
    selectedCost:
      providerFilter === "AWS"
        ? d.awsCost
        : providerFilter === "Azure"
        ? d.azureCost
        : d.totalCost,
  }));

  const totalCost = periodRows.reduce((a, r) => a + r.selectedCost, 0);
  const avgPerPeriod = periodRows.length ? totalCost / periodRows.length : 0;
  const peakPeriod = periodRows.reduce(
    (best, r) => (r.selectedCost > (best?.selectedCost ?? -1) ? r : best),
    null
  );

  return (
    <>
      <section className="kpi-grid">
        <SummaryCard
          title="Filtered Total Spend"
          value={formatCurrency(totalCost)}
          subtitle={`Provider: ${providerFilter} • ${granularity}`}
          icon={TrendingUp}
        />
        <SummaryCard
          title={granularity === "monthly" ? "Monthly Average Spend" : "Daily Average Spend"}
          value={formatCurrency(avgPerPeriod)}
          subtitle={`Across ${periodRows.length} ${granularity === "monthly" ? "month(s)" : "days"}`}
          icon={Calendar}
          iconBg="#ecfdf5"
          iconColor="#059669"
        />
        <SummaryCard
          title={granularity === "monthly" ? "Peak Monthly Spend" : "Peak Daily Spend"}
          value={peakPeriod ? formatCurrency(peakPeriod.selectedCost) : "—"}
          subtitle={peakPeriod ? `Occurred on ${peakPeriod.date}` : "No data"}
          badgeText={peakPeriod?.anomaly ? "Anomaly" : undefined}
          badgeVariant="warn"
          icon={Cloud}
          iconBg="#fffbeb"
          iconColor="#d97706"
        />
        <SummaryCard
          title="Active Billing Accounts"
          value={formatInteger(accountSpend.length)}
          subtitle={`${serviceSpend.length} active FOCUS services`}
          icon={Layers}
          iconBg="#eef2ff"
          iconColor="#4f46e5"
        />
      </section>

      <section className="grid-2">
        <SpendTrendChart
          data={filteredDailySpend}
          providerFilter={providerFilter}
          granularity={granularity}
        />
        <CategoryBreakdownChart
          title="Spend by FOCUS ServiceCategory"
          subtitle="Filtered category totals from DuckDB"
          data={categorySpend}
        />
      </section>

      <DataTable
        title={
          granularity === "monthly"
            ? "Monthly Cloud Expenditure Ledger"
            : "Daily Cloud Expenditure Ledger"
        }
        subtitle="Filtered period records from DuckDB analytics"
        rows={periodRows}
        rowKey={(r) => r.date}
        highlightRow={(r) => Boolean(r.anomaly)}
        columns={[
          { key: "date", label: granularity === "monthly" ? "Billing Month" : "Billing Date" },
          { key: "currency", label: "Currency" },
          {
            key: "awsCost",
            label: "AWS Spend",
            align: "right",
            render: (r) => formatCurrency(r.awsCost),
          },
          {
            key: "azureCost",
            label: "Azure Spend",
            align: "right",
            render: (r) => formatCurrency(r.azureCost),
          },
          {
            key: "selectedCost",
            label: "Selected Total",
            align: "right",
            render: (r) => <strong>{formatCurrency(r.selectedCost)}</strong>,
          },
          {
            key: "status",
            label: "Status",
            render: (r) =>
              r.anomaly ? (
                <span className="badge badge-warn">Compute Spike</span>
              ) : (
                <span className="badge badge-success">Normal</span>
              ),
          },
        ]}
      />

      <DataTable
        title="Account & Subscription Spend"
        subtitle="Account-level expenditure for selected filters"
        rows={accountSpend}
        rowKey={(r) => `${r.provider}-${r.accountId}`}
        columns={[
          { key: "provider", label: "Provider" },
          { key: "accountId", label: "Billing Account / Subscription" },
          {
            key: "services",
            label: "Services",
            align: "right",
            render: (r) => formatInteger(r.services),
          },
          {
            key: "lineItems",
            label: "Line Items",
            align: "right",
            render: (r) => formatInteger(r.lineItems),
          },
          {
            key: "shareOfProviderPct",
            label: "Provider Share",
            align: "right",
            render: (r) => formatPercent(r.shareOfProviderPct, 2),
          },
          {
            key: "totalCost",
            label: "EffectiveCost",
            align: "right",
            render: (r) => formatCurrency(r.totalCost),
          },
        ]}
      />
    </>
  );
}
