import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import ChartCard from "../common/ChartCard";
import { formatCurrency, formatPercent, formatShortDate } from "../../utils/formatters";

export function buildResourceSpikeSeries(anomalies = []) {
  return anomalies.map((item) => {
    const actual = Number(item.actual_cost ?? 0);
    const expected = Number(
      item.rolling_avg_7d !== null && item.rolling_avg_7d !== undefined
        ? item.rolling_avg_7d
        : item.previous_day_cost ?? actual
    );
    const resourceTail = String(item.resource_id || "Unallocated").split("/").pop();
    const shortRes =
      resourceTail.length > 18 ? `${resourceTail.slice(0, 15)}...` : resourceTail;

    return {
      id: item.anomaly_id,
      label: `${item.service_name} (${formatShortDate(item.billing_date)})`,
      shortLabel: `${shortRes} • ${formatShortDate(item.billing_date)}`,
      billingDate: item.billing_date,
      provider: item.provider_name,
      serviceName: item.service_name,
      resourceId: item.resource_id,
      currency: item.billing_currency || "INR",
      expectedCost: Number(expected.toFixed(2)),
      actualCost: Number(actual.toFixed(2)),
      varianceAmount: Number((actual - expected).toFixed(2)),
      costChangePct: item.cost_change_pct,
      severity: item.severity,
      anomalyScore: item.anomaly_score,
    };
  });
}

export default function AnomalySpikeComparisonChart({ anomalies = [] }) {
  const data = buildResourceSpikeSeries(anomalies);
  const currency = data[0]?.currency || "INR";

  return (
    <ChartCard
      title="Resource Spend: Actual vs. Expected Baseline"
      subtitle="Comparing anomalous daily cost against prior 7-day rolling expected average"
    >
      {data.length === 0 ? (
        <div
          style={{
            height: "100%",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "#64748b",
            fontSize: "13px",
          }}
        >
          No anomalous resource spikes match the current filters.
        </div>
      ) : (
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 10, right: 14, left: 8, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
            <XAxis
              dataKey="shortLabel"
              tick={{ fontSize: 11.5, fill: "#64748b" }}
              axisLine={{ stroke: "#cbd5e1" }}
            />
            <YAxis
              tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`}
              tick={{ fontSize: 12, fill: "#64748b" }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              formatter={(value, name) => [formatCurrency(value, currency), name]}
              labelFormatter={(_label, payload) => {
                const row = payload?.[0]?.payload;
                if (!row) return "";
                const pct =
                  row.costChangePct !== null && row.costChangePct !== undefined
                    ? `${row.costChangePct > 0 ? "+" : ""}${formatPercent(row.costChangePct, 1)}`
                    : "—";
                return `${row.provider} ${row.serviceName} (${row.billingDate}) • DoD: ${pct}`;
              }}
              contentStyle={{
                borderRadius: "8px",
                border: "1px solid #e2e8f0",
                fontSize: "12.5px",
              }}
            />
            <Legend wrapperStyle={{ fontSize: "12.5px" }} />
            <Bar
              dataKey="expectedCost"
              name="Expected (7D Avg)"
              fill="#94a3b8"
              radius={[4, 4, 0, 0]}
            />
            <Bar
              dataKey="actualCost"
              name="Actual Spend"
              fill="#dc2626"
              radius={[4, 4, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  );
}
