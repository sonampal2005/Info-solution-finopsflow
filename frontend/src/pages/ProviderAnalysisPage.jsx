import React from "react";
import { Cloud, Cpu, Database, Server } from "lucide-react";
import SummaryCard from "../components/common/SummaryCard";
import DataTable from "../components/common/DataTable";
import ProviderComparisonChart from "../components/charts/ProviderComparisonChart";
import CategoryBreakdownChart from "../components/charts/CategoryBreakdownChart";
import { formatCurrency, formatInteger, formatPercent } from "../utils/formatters";

export default function ProviderAnalysisPage({
  filteredDailySpend,
  providerSummary,
  serviceSpend,
  resourceDrivers,
  providerFilter,
}) {
  const aws = providerSummary.find((p) => p.provider === "AWS");
  const azure = providerSummary.find((p) => p.provider === "Azure");

  const totalAws = filteredDailySpend.reduce((acc, r) => acc + r.awsCost, 0);
  const totalAzure = filteredDailySpend.reduce((acc, r) => acc + r.azureCost, 0);

  const visibleServices = serviceSpend.map((s) => ({
    name: `${s.provider}: ${s.serviceName}`,
    totalCost: s.totalCost,
    color: s.provider === "AWS" ? "#f59e0b" : "#2563eb",
  }));

  const topResource = resourceDrivers[0];
  const dbSpend = serviceSpend
    .filter((s) => s.serviceCategory === "Databases")
    .reduce((acc, s) => acc + s.totalCost, 0);

  return (
    <>
      <section className="kpi-grid">
        <SummaryCard
          title="AWS Total (INR)"
          value={aws ? formatCurrency(aws.totalCost) : "₹0.00"}
          subtitle={
            aws
              ? `${aws.accounts} accounts • ${aws.services} services • Avg ${formatCurrency(aws.avgDailyCost)}/day`
              : "Filtered out"
          }
          badgeText={aws ? formatPercent(aws.sharePct, 1) : undefined}
          icon={Cloud}
          iconBg="#fffbeb"
          iconColor="#d97706"
        />
        <SummaryCard
          title="Azure Total (INR)"
          value={azure ? formatCurrency(azure.totalCost) : "₹0.00"}
          subtitle={
            azure
              ? `${azure.accounts} subscriptions • ${azure.services} services • Avg ${formatCurrency(azure.avgDailyCost)}/day`
              : "Filtered out"
          }
          badgeText={azure ? formatPercent(azure.sharePct, 1) : undefined}
          icon={Server}
          iconBg="#eff6ff"
          iconColor="#2563eb"
        />
        <SummaryCard
          title="Top Cost Driver"
          value={topResource ? formatCurrency(topResource.totalCost) : "—"}
          subtitle={
            topResource
              ? `${topResource.resourceId} • ${topResource.serviceName}`
              : "No records"
          }
          badgeText={topResource?.resourceId === "i-0f9e8d7c6b5a43210" ? "Spike Driver" : undefined}
          badgeVariant="warn"
          icon={Cpu}
          iconBg="#fef2f2"
          iconColor="#dc2626"
        />
        <SummaryCard
          title="Database Spend Combined"
          value={formatCurrency(dbSpend)}
          subtitle="AmazonRDS + Azure SQL Database (filtered)"
          icon={Database}
          iconBg="#ecfdf5"
          iconColor="#059669"
        />
      </section>

      <section className="grid-2">
        <ProviderComparisonChart
          awsTotal={providerFilter === "Azure" ? 0 : totalAws}
          azureTotal={providerFilter === "AWS" ? 0 : totalAzure}
        />
        <CategoryBreakdownChart
          title="Service Mix by Provider (FOCUS 1.0)"
          subtitle="Amber = AWS, Blue = Azure"
          data={visibleServices}
        />
      </section>

      <DataTable
        title="Provider Comparison Summary"
        subtitle="Explicit currency-isolated multi-cloud comparison"
        rows={providerSummary}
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
        title="Resource-Level Cost Drivers & Attribution"
        subtitle="Individual cloud resources in selected window"
        rows={resourceDrivers}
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
          { key: "businessUnit", label: "Attribution" },
          { key: "note", label: "Workload Note" },
          {
            key: "totalCost",
            label: "Filtered Cost",
            align: "right",
            render: (r) => <strong>{formatCurrency(r.totalCost)}</strong>,
          },
        ]}
      />
    </>
  );
}
