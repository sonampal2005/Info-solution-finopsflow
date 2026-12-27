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
import { formatCurrency, formatShortDate } from "../../utils/formatters";

export default function SpendTrendChart({ data, providerFilter = "ALL" }) {
  const showAws = providerFilter === "ALL" || providerFilter === "AWS";
  const showAzure = providerFilter === "ALL" || providerFilter === "Azure";

  return (
    <ChartCard
      title="Daily Cloud Spend Trend (INR)"
      subtitle="Stacked daily EffectiveCost across AWS and Azure (Dec 10 EC2 compute spike highlighted)"
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 12, left: 6, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={formatShortDate}
            tick={{ fontSize: 12, fill: "#64748b" }}
            axisLine={{ stroke: "#cbd5e1" }}
          />
          <YAxis
            tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`}
            tick={{ fontSize: 12, fill: "#64748b" }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            formatter={(value, name) => [formatCurrency(value, "INR"), name]}
            labelFormatter={(label) => `Billing Date: ${label}`}
            contentStyle={{
              borderRadius: "8px",
              border: "1px solid #e2e8f0",
              fontSize: "12.5px",
            }}
          />
          <Legend wrapperStyle={{ fontSize: "12.5px" }} />
          {showAws && (
            <Bar
              dataKey="awsCost"
              name="AWS"
              stackId="spend"
              fill="#f59e0b"
              radius={showAzure ? [0, 0, 0, 0] : [4, 4, 0, 0]}
            />
          )}
          {showAzure && (
            <Bar
              dataKey="azureCost"
              name="Azure"
              stackId="spend"
              fill="#2563eb"
              radius={[4, 4, 0, 0]}
            />
          )}
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
