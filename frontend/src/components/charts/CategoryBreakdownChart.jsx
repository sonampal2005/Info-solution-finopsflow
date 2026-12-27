import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import ChartCard from "../common/ChartCard";
import { formatCurrency } from "../../utils/formatters";

export default function CategoryBreakdownChart({
  title,
  subtitle,
  data,
  nameKey = "name",
  valueKey = "totalCost",
  colors = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ec4899", "#64748b"],
}) {
  return (
    <ChartCard title={title} subtitle={subtitle}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ top: 4, right: 20, left: 20, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
          <XAxis
            type="number"
            tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`}
            tick={{ fontSize: 12, fill: "#64748b" }}
          />
          <YAxis
            type="category"
            dataKey={nameKey}
            width={138}
            tick={{ fontSize: 12, fill: "#334155" }}
          />
          <Tooltip
            formatter={(value) => [formatCurrency(value, "INR"), "Effective Cost"]}
            contentStyle={{
              borderRadius: "8px",
              border: "1px solid #e2e8f0",
              fontSize: "12.5px",
            }}
          />
          <Bar dataKey={valueKey} radius={[0, 5, 5, 0]}>
            {data.map((entry, idx) => (
              <Cell
                key={entry[nameKey]}
                fill={entry.color || colors[idx % colors.length]}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
