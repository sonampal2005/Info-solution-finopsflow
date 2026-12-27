import React from "react";
import { Cloud, Cpu, Database, Server } from "lucide-react";
import SummaryCard from "../components/common/SummaryCard";
import DataTable from "../components/common/DataTable";
import SpendTrendChart from "../components/charts/SpendTrendChart";
import CategoryBreakdownChart from "../components/charts/CategoryBreakdownChart";
import {
  PROVIDER_SUMMARY,
  RESOURCE_DRIVERS,
  SERVICE_SPEND,
} from "../data/finopsSnapshot";
import { formatCurrency, formatInteger, formatPercent } from "../utils/formatters";

export default function ProviderAnalysisPage({ filteredDailySpend, providerFilter }) {
  const aws = PROVIDER_SUMMARY[0];
  const azure = PROVIDER_SUMMARY[1];

  const visibleServices = SERVICE_SPEND.filter(
    (s) => providerFilter === "ALL" || s.provider === providerFilter
  ).map((s) => ({
    name: `${s.provider}: ${s.serviceName}`,
    totalCost: s.totalCost,
    color: s.provider === "AWS" ? "#f59e0b" : "#2563eb",
  }));

  const visibleResources = RESOURCE_DRIVERS.filter(
    (r) => providerFilter === "ALL" || r.provider === providerFilter
  );

  return (
    <>
      <section className="kpi-grid">
        <SummaryCard
          title="AWS Total (INR)"
          value={formatCurrency(aws.totalCost)}
          subtitle={`${aws.accounts} accounts • ${aws.services} services • Avg ${formatCurrency(aws.avgDailyCost)}/day`}
          badgeText={formatPercent(aws.sharePct, 1)}
          icon={Cloud}
          iconBg="#fffbeb"
          iconColor="#d97706"
        />
        <SummaryCard
          title="Azure Total (INR)"
          value={formatCurrency(azure.totalCost)}
          subtitle={`${azure.accounts} subscriptions • ${azure.services} services • Avg ${formatCurrency(azure.avgDailyCost)}/day`}
          badgeText={formatPercent(azure.sharePct, 1)}
          icon={Server}
          iconBg="#eff6ff"
          iconColor="#2563eb"
        />
        <SummaryCard
          title="Top Cost Driver (EC2)"
          value={formatCurrency(160647.48)}
          subtitle="i-0f9e8d7c6b5a43210 • Data & Analytics"
          badgeText="Peak ₹29,494"
          badgeVariant="warn"
          icon={Cpu}
          iconBg="#fef2f2"
          iconColor="#dc2626"
        />
        <SummaryCard
          title="Database Spend Combined"
          value={formatCurrency(48171.90 + 36781.80)}
          subtitle="AmazonRDS ₹48,171.90 + Azure SQL ₹36,781.80"
          icon={Database}
          iconBg="#ecfdf5"
          iconColor="#059669"
        />
      </section>

      <section className="grid-2">
        <SpendTrendChart data={filteredDailySpend} providerFilter={providerFilter} />
        <CategoryBreakdownChart
          title="Service Mix by Provider (FOCUS 1.0)"
          subtitle="Amber = AWS, Blue = Azure"
          data={visibleServices}
        />
      </section>

      <DataTable
        title="Provider Comparison Summary (analytics.fct_monthly_cloud_cost)"
        subtitle="Explicit currency-isolated multi-cloud comparison"
        rows={PROVIDER_SUMMARY.filter(
          (p) => providerFilter === "ALL" || p.provider === providerFilter
        )}
        rowKey={(r) => r.provider}
        columns={[
          { key: "provider", label: "Provider" },
          { key: "publisher", label: "Publisher" },
          {
            key: "accounts",
            label: "Accounts",
            align: "right",
            render: (r) => formatInteger(r.accounts),
          },
          {
            key: "lineItems",
            label: "Records",
            align: "right",
            render: (r) => formatInteger(r.lineItems),
          },
          {
            key: "avgDailyCost",
            label: "Avg Daily Cost",
            align: "right",
            render: (r) => formatCurrency(r.avgDailyCost),
          },
          {
            key: "peakDailyCost",
            label: "Peak Daily Cost",
            align: "right",
            render: (r) => formatCurrency(r.peakDailyCost),
          },
          {
            key: "sharePct",
            label: "Cloud Share",
            align: "right",
            render: (r) => formatPercent(r.sharePct, 1),
          },
          {
            key: "totalCost",
            label: "Total EffectiveCost",
            align: "right",
            render: (r) => <strong>{formatCurrency(r.totalCost)}</strong>,
          },
        ]}
      />

      <DataTable
        title="Resource-Level Cost Drivers & Business Attribution"
        subtitle="Individual cloud resources mapped to Business Units (shared rows split dynamically)"
        rows={visibleResources}
        rowKey={(r) => `${r.provider}-${r.serviceName}-${r.resourceId}`}
        highlightRow={(r) => r.resourceId === "i-0f9e8d7c6b5a43210"}
        columns={[
          { key: "provider", label: "Provider" },
          { key: "serviceName", label: "Service" },
          {
            key: "resourceId",
            label: "Resource ID",
            render: (r) => <code>{r.resourceId}</code>,
          },
          { key: "businessUnit", label: "Allocated To" },
          { key: "note", label: "Workload Note" },
          {
            key: "totalCost",
            label: "14-Day Cost",
            align: "right",
            render: (r) => <strong>{formatCurrency(r.totalCost)}</strong>,
          },
        ]}
      />
    </>
  );
}
