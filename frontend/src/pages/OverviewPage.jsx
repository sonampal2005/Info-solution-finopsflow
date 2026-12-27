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
import CategoryBreakdownChart from "../components/charts/CategoryBreakdownChart";
import {
  BUSINESS_UNIT_COSTS,
  SERVICE_SPEND,
} from "../data/finopsSnapshot";
import {
  formatCurrency,
  formatInteger,
  formatPercent,
  formatUnitCost,
} from "../utils/formatters";

export default function OverviewPage({
  filteredDailySpend,
  filteredUnitEconomics,
  providerFilter,
}) {
  const totalAws = filteredDailySpend.reduce((acc, r) => acc + r.awsCost, 0);
  const totalAzure = filteredDailySpend.reduce((acc, r) => acc + r.azureCost, 0);
  const totalSelectedSpend =
    providerFilter === "AWS"
      ? totalAws
      : providerFilter === "Azure"
      ? totalAzure
      : totalAws + totalAzure;

  const dayCount = filteredUnitEconomics.length || 1;
  const avgDau =
    filteredUnitEconomics.reduce((acc, r) => acc + r.activeUsers, 0) / dayCount;
  const totalApi = filteredUnitEconomics.reduce((acc, r) => acc + r.apiRequests, 0);
  const totalApiCost = filteredUnitEconomics.reduce(
    (acc, r) => acc + r.apiAllocatedCost,
    0
  );
  const totalTx = filteredUnitEconomics.reduce((acc, r) => acc + r.transactions, 0);
  const totalTxCost = filteredUnitEconomics.reduce(
    (acc, r) => acc + r.txAllocatedCost,
    0
  );

  const cpau =
    avgDau > 0 ? filteredUnitEconomics.reduce((a, r) => a + r.totalCost, 0) / avgDau : null;
  const cpar1k = totalApi > 0 ? (totalApiCost / totalApi) * 1000 : null;
  const cpt = totalTx > 0 ? totalTxCost / totalTx : null;

  const topServices = SERVICE_SPEND.filter(
    (s) => providerFilter === "ALL" || s.provider === providerFilter
  ).slice(0, 6);

  return (
    <>
      <div className="callout-banner callout-warn">
        <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <strong>Dec 10 Compute Spike Detected:</strong> AWS EC2 instance{" "}
          <code>i-0f9e8d7c6b5a43210</code> (Data &amp; Analytics) jumped{" "}
          <strong>2.92x</strong> above baseline, raising daily cloud spend to{" "}
          <strong>{formatCurrency(52144.53)}</strong> and Cost per Active User to{" "}
          <strong>{formatUnitCost(4.299871, "INR", 2)}</strong> while user traffic stayed flat.
        </div>
      </div>

      <section className="kpi-grid">
        <SummaryCard
          title="Total Cloud Spend"
          value={formatCurrency(totalSelectedSpend)}
          subtitle={`${filteredDailySpend.length} billing days • ${providerFilter === "ALL" ? "AWS + Azure" : providerFilter}`}
          badgeText="FOCUS 1.0"
          badgeVariant="success"
          icon={DollarSign}
          iconBg="#eff6ff"
          iconColor="#2563eb"
        />
        <SummaryCard
          title="Avg Daily Active Users"
          value={formatInteger(Math.round(avgDau))}
          subtitle={cpau ? `Platform Cost/User: ${formatUnitCost(cpau, "INR", 2)}` : "No activity rows"}
          badgeText="Users"
          icon={Users}
          iconBg="#ecfdf5"
          iconColor="#059669"
        />
        <SummaryCard
          title="Cost / 1k API Requests"
          value={formatUnitCost(cpar1k, "INR", 4)}
          subtitle={`${formatInteger(totalApi)} total API requests`}
          badgeText="Core Platform"
          icon={Activity}
          iconBg="#eef2ff"
          iconColor="#4f46e5"
        />
        <SummaryCard
          title="Cost / Transaction"
          value={formatUnitCost(cpt, "INR", 4)}
          subtitle={`${formatInteger(totalTx)} successful transactions`}
          badgeText="Commerce"
          icon={Layers}
          iconBg="#fffbeb"
          iconColor="#d97706"
        />
      </section>

      <section className="grid-2-wide">
        <SpendTrendChart data={filteredDailySpend} providerFilter={providerFilter} />
        <CategoryBreakdownChart
          title="Business Unit Allocation (Day 16)"
          subtitle="Full-period EffectiveCost split across Business Units"
          data={BUSINESS_UNIT_COSTS.map((b) => ({
            name: b.businessUnit,
            totalCost: b.totalCost,
            color: b.color,
          }))}
        />
      </section>

      <DataTable
        title="Top Cloud Services by EffectiveCost"
        subtitle="Standardized FOCUS 1.0 services filtered by active provider selection"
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
