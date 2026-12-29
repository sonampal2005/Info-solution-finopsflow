import React from "react";
import {
  Activity,
  AlertTriangle,
  Cloud,
  DollarSign,
  Layers,
  Users,
} from "lucide-react";
import SummaryCard from "../components/common/SummaryCard";
import DataTable from "../components/common/DataTable";
import SpendTrendChart from "../components/charts/SpendTrendChart";
import ProviderComparisonChart from "../components/charts/ProviderComparisonChart";
import CategoryBreakdownChart from "../components/charts/CategoryBreakdownChart";
import {
  formatCurrency,
  formatInteger,
  formatPercent,
  formatUnitCost,
} from "../utils/formatters";

export default function OverviewPage({
  filteredDailySpend,
  unitEconomicsOverall,
  businessUnitCosts,
  serviceSpend,
  providerSummary,
  providerFilter,
  granularity = "daily",
}) {
  const totalAws = filteredDailySpend.reduce((acc, r) => acc + r.awsCost, 0);
  const totalAzure = filteredDailySpend.reduce((acc, r) => acc + r.azureCost, 0);
  const totalSelectedSpend =
    providerFilter === "AWS"
      ? totalAws
      : providerFilter === "Azure"
      ? totalAzure
      : totalAws + totalAzure;

  const hasDec10Spike = filteredDailySpend.some(
    (d) => d.date === "2026-12-10" || d.anomaly
  );
  const topServices = serviceSpend.slice(0, 6);

  const awsRow = providerSummary.find((p) => p.provider === "AWS");
  const azureRow = providerSummary.find((p) => p.provider === "Azure");

  return (
    <>
      {hasDec10Spike && (
        <div className="callout-banner callout-warn">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
          <div>
            <strong>Cost Spike Detected (2026-12-10):</strong> AWS EC2 instance{" "}
            <code>i-0f9e8d7c6b5a43210</code> (Data &amp; Analytics) surged{" "}
            <strong>2.92x</strong> above baseline, raising daily cloud spend to{" "}
            <strong>{formatCurrency(52144.53)}</strong> and Cost per Active User to{" "}
            <strong>{formatUnitCost(4.299871, "INR", 2)}</strong> while user traffic stayed flat.
          </div>
        </div>
      )}

      <section className="kpi-grid">
        <SummaryCard
          title="Total Cloud Spending"
          value={formatCurrency(totalSelectedSpend)}
          subtitle={
            providerFilter === "ALL" && awsRow && azureRow
              ? `AWS ${formatCurrency(awsRow.totalCost)} • Azure ${formatCurrency(azureRow.totalCost)}`
              : `${providerFilter} • ${filteredDailySpend.length} ${granularity === "monthly" ? "month(s)" : "days"}`
          }
          badgeText="FOCUS 1.0"
          badgeVariant="success"
          icon={DollarSign}
          iconBg="#eff6ff"
          iconColor="#2563eb"
        />
        <SummaryCard
          title="Cost per Active User"
          value={
            unitEconomicsOverall
              ? formatUnitCost(unitEconomicsOverall.costPerActiveUser, "INR", 4)
              : "Unavailable"
          }
          subtitle={
            unitEconomicsOverall
              ? `Avg DAU: ${formatInteger(Math.round(unitEconomicsOverall.avgDau))}`
              : "No user activity"
          }
          badgeText="Platform TCO"
          icon={Users}
          iconBg="#ecfdf5"
          iconColor="#059669"
        />
        <SummaryCard
          title="Cost per API Request"
          value={
            unitEconomicsOverall
              ? formatUnitCost(unitEconomicsOverall.costPerApiRequest, "INR", 6)
              : "Unavailable"
          }
          subtitle={
            unitEconomicsOverall
              ? `${formatUnitCost(unitEconomicsOverall.costPer1kApi, "INR", 2)} / 1k • ${formatInteger(unitEconomicsOverall.apiRequests)} reqs`
              : "No API traffic"
          }
          badgeText="Core Platform"
          icon={Activity}
          iconBg="#eef2ff"
          iconColor="#4f46e5"
        />
        <SummaryCard
          title="Cost per Transaction"
          value={
            unitEconomicsOverall
              ? formatUnitCost(unitEconomicsOverall.costPerTx, "INR", 4)
              : "Unavailable"
          }
          subtitle={
            unitEconomicsOverall
              ? `${formatInteger(unitEconomicsOverall.transactions)} successful transactions`
              : "No transactions"
          }
          badgeText="Commerce"
          icon={Layers}
          iconBg="#fffbeb"
          iconColor="#d97706"
        />
      </section>

      <section className="grid-2-wide">
        <SpendTrendChart
          data={filteredDailySpend}
          providerFilter={providerFilter}
          granularity={granularity}
        />
        <ProviderComparisonChart
          awsTotal={providerFilter === "Azure" ? 0 : totalAws}
          azureTotal={providerFilter === "AWS" ? 0 : totalAzure}
        />
      </section>

      <section className="grid-2">
        <CategoryBreakdownChart
          title="Business Unit Allocation"
          subtitle="EffectiveCost split across Business Units"
          data={businessUnitCosts.map((b) => ({
            name: b.businessUnit,
            totalCost: b.totalCost,
            color: b.color,
          }))}
        />
        <CategoryBreakdownChart
          title="Top Cloud Services"
          subtitle="Filtered EffectiveCost by FOCUS service"
          data={topServices.map((s) => ({
            name: s.serviceName,
            totalCost: s.totalCost,
            color: s.provider === "AWS" ? "#f59e0b" : "#2563eb",
          }))}
        />
      </section>

      <DataTable
        title="Service-Wise Cost Breakdown"
        subtitle="Standardized FOCUS 1.0 services filtered by active provider and date selection"
        rows={topServices}
        rowKey={(row) => `${row.provider}-${row.serviceName}`}
        columns={[
          {
            key: "provider",
            label: "Provider",
            render: (row) => (
              <span
                className={`badge ${
                  row.provider === "AWS" ? "badge-aws" : "badge-azure"
                }`}
              >
                <Cloud size={12} /> {row.provider}
              </span>
            ),
          },
          { key: "serviceName", label: "Service" },
          { key: "serviceCategory", label: "FOCUS Category" },
          {
            key: "lineItems",
            label: "Records",
            align: "right",
            render: (row) => formatInteger(row.lineItems),
          },
          {
            key: "shareOfProviderPct",
            label: "Share of Provider",
            align: "right",
            render: (row) => formatPercent(row.shareOfProviderPct, 2),
          },
          {
            key: "totalCost",
            label: "EffectiveCost",
            align: "right",
            render: (row) => formatCurrency(row.totalCost),
          },
        ]}
      />
    </>
  );
}
