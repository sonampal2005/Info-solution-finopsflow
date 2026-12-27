import React from "react";
import { Calendar, Cloud, Layers, TrendingUp } from "lucide-react";
import SummaryCard from "../components/common/SummaryCard";
import DataTable from "../components/common/DataTable";
import SpendTrendChart from "../components/charts/SpendTrendChart";
import CategoryBreakdownChart from "../components/charts/CategoryBreakdownChart";
import { ACCOUNT_SPEND, SERVICE_SPEND } from "../data/finopsSnapshot";
import { formatCurrency, formatInteger, formatPercent } from "../utils/formatters";

export default function CloudSpendingPage({ filteredDailySpend, providerFilter }) {
  const dailyRows = filteredDailySpend.map((d) => ({
    ...d,
    selectedCost:
      providerFilter === "AWS"
        ? d.awsCost
        : providerFilter === "Azure"
        ? d.azureCost
        : d.totalCost,
  }));

  const totalCost = dailyRows.reduce((a, r) => a + r.selectedCost, 0);
  const avgDaily = dailyRows.length ? totalCost / dailyRows.length : 0;
  const peakDay = dailyRows.reduce(
    (best, r) => (r.selectedCost > (best?.selectedCost ?? -1) ? r : best),
    null
  );

  const visibleServices = SERVICE_SPEND.filter(
    (s) => providerFilter === "ALL" || s.provider === providerFilter
  );

  // Aggregate by FOCUS ServiceCategory dynamically for the bar chart
  const categoryMap = {};
  visibleServices.forEach((s) => {
    categoryMap[s.serviceCategory] = (categoryMap[s.serviceCategory] || 0) + s.totalCost;
  });
  const categoryRows = Object.entries(categoryMap)
    .map(([name, cost]) => ({ name, totalCost: Number(cost.toFixed(2)) }))
    .sort((a, b) => b.totalCost - a.totalCost);

  const visibleAccounts = ACCOUNT_SPEND.filter(
    (a) => providerFilter === "ALL" || a.provider === providerFilter
  );

  return (
    <>
      <section className="kpi-grid">
        <SummaryCard
          title="Filtered Total Spend"
          value={formatCurrency(totalCost)}
          subtitle={`Provider filter: ${providerFilter}`}
          icon={TrendingUp}
        />
        <SummaryCard
          title="Daily Average Spend"
          value={formatCurrency(avgDaily)}
          subtitle={`Across ${dailyRows.length} active days`}
          icon={Calendar}
          iconBg="#ecfdf5"
          iconColor="#059669"
        />
        <SummaryCard
          title="Peak Daily Spend"
          value={peakDay ? formatCurrency(peakDay.selectedCost) : "—"}
          subtitle={peakDay ? `Occurred on ${peakDay.date}` : "No data"}
          badgeText={peakDay?.anomaly ? "Anomaly" : undefined}
          badgeVariant="warn"
          icon={Cloud}
          iconBg="#fffbeb"
          iconColor="#d97706"
        />
        <SummaryCard
          title="Active Billing Accounts"
          value={formatInteger(visibleAccounts.length)}
          subtitle={`${visibleServices.length} active FOCUS services`}
          icon={Layers}
          iconBg="#eef2ff"
          iconColor="#4f46e5"
        />
      </section>

      <section className="grid-2">
        <SpendTrendChart data={filteredDailySpend} providerFilter={providerFilter} />
        <CategoryBreakdownChart
          title="Spend by FOCUS ServiceCategory"
          subtitle="Standardized FOCUS 1.0 category totals (full 14-day window)"
          data={categoryRows}
        />
      </section>

      <DataTable
        title="Daily Cloud Expenditure Ledger"
        subtitle="Filtered daily records from analytics.fct_daily_cloud_cost"
        rows={dailyRows}
        rowKey={(r) => r.date}
        highlightRow={(r) => Boolean(r.anomaly)}
        columns={[
          { key: "date", label: "Billing Date" },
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
        subtitle="Account-level expenditure from analytics.fct_account_spend"
        rows={visibleAccounts}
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
