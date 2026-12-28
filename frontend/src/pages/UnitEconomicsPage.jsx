import React from "react";
import { Activity, Info, Layers, ShieldAlert, Users } from "lucide-react";
import SummaryCard from "../components/common/SummaryCard";
import DataTable from "../components/common/DataTable";
import UnitEconomicsTrendChart from "../components/charts/UnitEconomicsTrendChart";
import CategoryBreakdownChart from "../components/charts/CategoryBreakdownChart";
import { BUSINESS_UNIT_COSTS } from "../data/finopsSnapshot";
import {
  formatCurrency,
  formatInteger,
  formatUnitCost,
} from "../utils/formatters";

export default function UnitEconomicsPage({
  filteredUnitEconomics,
  businessUnitCosts = BUSINESS_UNIT_COSTS,
}) {
  const days = filteredUnitEconomics.length || 1;
  const totalCost = filteredUnitEconomics.reduce((a, r) => a + r.totalCost, 0);
  const totalApiCost = filteredUnitEconomics.reduce((a, r) => a + r.apiAllocatedCost, 0);
  const totalTxCost = filteredUnitEconomics.reduce((a, r) => a + r.txAllocatedCost, 0);
  const avgDau =
    filteredUnitEconomics.reduce((a, r) => a + r.activeUsers, 0) / days;
  const avgPremium =
    filteredUnitEconomics.reduce((a, r) => a + r.premiumUsers, 0) / days;
  const totalApiReqs = filteredUnitEconomics.reduce((a, r) => a + r.apiRequests, 0);
  const totalTxs = filteredUnitEconomics.reduce((a, r) => a + r.transactions, 0);

  const periodCpau = avgDau > 0 ? totalCost / avgDau : null;
  const periodCpar1k = totalApiReqs > 0 ? (totalApiCost / totalApiReqs) * 1000 : null;
  const periodCpt = totalTxs > 0 ? totalTxCost / totalTxs : null;

  return (
    <>
      <div className="callout-banner callout-info">
        <Info size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <strong>Methodology:</strong> API unit cost uses{" "}
          <code>Core Platform &amp; API</code> allocated spend, Transaction unit cost uses{" "}
          <code>Commerce &amp; Checkout</code>, and monthly Cost per Active User divides
          period spend by <strong>Avg Daily Active Users</strong> (never summing DAU into
          fake unique MAU). <strong>Cost per Premium User</strong> is explicitly marked{" "}
          <code>Unavailable</code> until a dedicated Premium-tier cost bucket is allocated.
        </div>
      </div>

      <section className="kpi-grid">
        <SummaryCard
          title="Period Cost / Active User"
          value={formatUnitCost(periodCpau, "INR", 4)}
          subtitle={`Spend ${formatCurrency(totalCost)} / ${formatInteger(Math.round(avgDau))} avg DAU`}
          badgeText="Available"
          badgeVariant="success"
          icon={Users}
          iconBg="#ecfdf5"
          iconColor="#059669"
        />
        <SummaryCard
          title="Cost / Premium User"
          value="Unavailable"
          subtitle={`Avg Premium DAU: ${formatInteger(Math.round(avgPremium))} (no tier cost bucket)`}
          badgeText="Not Fabricated"
          badgeVariant="warn"
          icon={ShieldAlert}
          iconBg="#fffbeb"
          iconColor="#d97706"
          muted
        />
        <SummaryCard
          title="Cost / 1k API Requests"
          value={formatUnitCost(periodCpar1k, "INR", 4)}
          subtitle={`API Cost ${formatCurrency(totalApiCost)} / ${formatInteger(totalApiReqs)} reqs`}
          badgeText="Available"
          badgeVariant="success"
          icon={Activity}
          iconBg="#eff6ff"
          iconColor="#2563eb"
        />
        <SummaryCard
          title="Cost / Transaction"
          value={formatUnitCost(periodCpt, "INR", 4)}
          subtitle={`Commerce ${formatCurrency(totalTxCost)} / ${formatInteger(totalTxs)} tx`}
          badgeText="Available"
          badgeVariant="success"
          icon={Layers}
          iconBg="#eef2ff"
          iconColor="#4f46e5"
        />
      </section>

      <section className="grid-2-wide">
        <UnitEconomicsTrendChart data={filteredUnitEconomics} />
        <CategoryBreakdownChart
          title="Direct vs. Shared Business Unit Totals"
          subtitle="Denominator numerators reconciled to allocated cloud spend"
          data={businessUnitCosts.map((b) => ({
            name: b.businessUnit,
            totalCost: b.totalCost,
            color: b.color,
          }))}
        />
      </section>

      <DataTable
        title="Daily Unit Economics Table (analytics.fct_daily_unit_economics)"
        subtitle="Dec 10 compute spike raised Cost/User to ₹4.30 while API & Transaction unit costs stayed stable"
        rows={filteredUnitEconomics}
        rowKey={(r) => r.date}
        highlightRow={(r) => r.date === "2026-12-10"}
        columns={[
          { key: "date", label: "Date" },
          {
            key: "totalCost",
            label: "Total Spend",
            align: "right",
            render: (r) => formatCurrency(r.totalCost),
          },
          {
            key: "activeUsers",
            label: "Active Users",
            align: "right",
            render: (r) => formatInteger(r.activeUsers),
          },
          {
            key: "apiRequests",
            label: "API Requests",
            align: "right",
            render: (r) => formatInteger(r.apiRequests),
          },
          {
            key: "transactions",
            label: "Transactions",
            align: "right",
            render: (r) => formatInteger(r.transactions),
          },
          {
            key: "costPerActiveUser",
            label: "Cost / User",
            align: "right",
            render: (r) => <strong>{formatUnitCost(r.costPerActiveUser, "INR", 4)}</strong>,
          },
          {
            key: "costPer1kApi",
            label: "Cost / 1k API",
            align: "right",
            render: (r) => formatUnitCost(r.costPer1kApi, "INR", 4),
          },
          {
            key: "costPerTx",
            label: "Cost / Tx",
            align: "right",
            render: (r) => formatUnitCost(r.costPerTx, "INR", 4),
          },
        ]}
      />
    </>
  );
}
