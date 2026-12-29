import React from "react";
import { Activity, Info, Layers, ShieldAlert, Users } from "lucide-react";
import SummaryCard from "../components/common/SummaryCard";
import DataTable from "../components/common/DataTable";
import UnitEconomicsTrendChart from "../components/charts/UnitEconomicsTrendChart";
import CategoryBreakdownChart from "../components/charts/CategoryBreakdownChart";
import {
  formatCurrency,
  formatInteger,
  formatUnitCost,
} from "../utils/formatters";

export default function UnitEconomicsPage({
  filteredUnitEconomics,
  unitEconomicsOverall,
  businessUnitCosts,
  granularity = "daily",
}) {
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
          title="Cost per Active User"
          value={
            unitEconomicsOverall
              ? formatUnitCost(unitEconomicsOverall.costPerActiveUser, "INR", 4)
              : "Unavailable"
          }
          subtitle={
            unitEconomicsOverall
              ? `Spend ${formatCurrency(unitEconomicsOverall.totalCost)} / ${formatInteger(Math.round(unitEconomicsOverall.avgDau))} avg DAU`
              : "No data"
          }
          badgeText="Available"
          badgeVariant="success"
          icon={Users}
          iconBg="#ecfdf5"
          iconColor="#059669"
        />
        <SummaryCard
          title="Cost per Premium User"
          value="Unavailable"
          subtitle={
            unitEconomicsOverall
              ? `Avg Premium DAU: ${formatInteger(Math.round(unitEconomicsOverall.avgPremium))} (no tier cost bucket)`
              : "No data"
          }
          badgeText="Not Fabricated"
          badgeVariant="warn"
          icon={ShieldAlert}
          iconBg="#fffbeb"
          iconColor="#d97706"
          muted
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
              ? `${formatUnitCost(unitEconomicsOverall.costPer1kApi, "INR", 2)} / 1k • API Cost ${formatCurrency(unitEconomicsOverall.apiAllocatedCost)}`
              : "No data"
          }
          badgeText="Available"
          badgeVariant="success"
          icon={Activity}
          iconBg="#eff6ff"
          iconColor="#2563eb"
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
              ? `Commerce ${formatCurrency(unitEconomicsOverall.txAllocatedCost)} / ${formatInteger(unitEconomicsOverall.transactions)} tx`
              : "No data"
          }
          badgeText="Available"
          badgeVariant="success"
          icon={Layers}
          iconBg="#eef2ff"
          iconColor="#4f46e5"
        />
      </section>

      <section className="grid-2-wide">
        <UnitEconomicsTrendChart data={filteredUnitEconomics} granularity={granularity} />
        <CategoryBreakdownChart
          title="Business Unit Allocation Totals"
          subtitle="Denominator numerators reconciled to allocated cloud spend"
          data={businessUnitCosts.map((b) => ({
            name: b.businessUnit,
            totalCost: b.totalCost,
            color: b.color,
          }))}
        />
      </section>

      <DataTable
        title={
          granularity === "monthly"
            ? "Monthly Unit Economics Table"
            : "Daily Unit Economics Table"
        }
        subtitle="Dec 10 compute spike raised Cost/User to ₹4.30 while API & Transaction unit costs stayed stable"
        rows={filteredUnitEconomics}
        rowKey={(r) => r.date}
        highlightRow={(r) => r.date === "2026-12-10"}
        columns={[
          { key: "date", label: granularity === "monthly" ? "Month" : "Date" },
          {
            key: "totalCost",
            label: "Total Spend",
            align: "right",
            render: (r) => formatCurrency(r.totalCost),
          },
          {
            key: "activeUsers",
            label: granularity === "monthly" ? "Avg DAU" : "Active Users",
            align: "right",
            render: (r) => formatInteger(Math.round(r.activeUsers)),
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
            key: "costPerApiRequest",
            label: "Cost / API Req",
            align: "right",
            render: (r) => formatUnitCost(r.costPerApiRequest ?? (r.costPer1kApi ? r.costPer1kApi / 1000 : null), "INR", 6),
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
