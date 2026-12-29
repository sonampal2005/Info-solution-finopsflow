import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import ChartCard from "../common/ChartCard";
import { formatShortDate, formatUnitCost } from "../../utils/formatters";

export default function UnitEconomicsTrendChart({ data, granularity = "daily" }) {
  const isMonthly = granularity === "monthly";
  const title = isMonthly
    ? "Monthly Unit Economics Comparison"
    : "Daily Unit Economics Efficiency Trend";
  const subtitle = isMonthly
    ? "Monthly cost per active user and transaction across billing periods"
    : "Cost per Active User vs. Cost per 1k API Requests and Transaction";

  return (
    <ChartCard title={title} subtitle={subtitle}>
      <ResponsiveContainer width="100%" height="100%">
        {isMonthly ? (
          <BarChart data={data} margin={{ top: 8, right: 16, left: 4, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
            <XAxis
              dataKey="date"
              tickFormatter={formatShortDate}
              tick={{ fontSize: 12, fill: "#64748b" }}
            />
            <YAxis
              tickFormatter={(v) => `₹${v.toFixed(1)}`}
              tick={{ fontSize: 12, fill: "#64748b" }}
            />
            <Tooltip
              formatter={(value, name) => [formatUnitCost(value, "INR", 4), name]}
              labelFormatter={(label) => `Month: ${label}`}
              contentStyle={{
                borderRadius: "8px",
                border: "1px solid #e2e8f0",
                fontSize: "12.5px",
              }}
            />
            <Legend wrapperStyle={{ fontSize: "12.5px" }} />
            <Bar dataKey="costPerActiveUser" name="Cost / Active User" fill="#dc2626" radius={[4, 4, 0, 0]} />
            <Bar dataKey="costPer1kApi" name="Cost / 1k API Requests" fill="#2563eb" radius={[4, 4, 0, 0]} />
            <Bar dataKey="costPerTx" name="Cost / Transaction" fill="#059669" radius={[4, 4, 0, 0]} />
          </BarChart>
        ) : (
          <LineChart data={data} margin={{ top: 8, right: 16, left: 4, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
            <XAxis
              dataKey="date"
              tickFormatter={formatShortDate}
              tick={{ fontSize: 12, fill: "#64748b" }}
            />
            <YAxis
              yAxisId="left"
              tickFormatter={(v) => `₹${v.toFixed(2)}`}
              tick={{ fontSize: 12, fill: "#64748b" }}
            />
            <YAxis
              yAxisId="right"
              orientation="right"
              tickFormatter={(v) => `₹${v.toFixed(1)}`}
              tick={{ fontSize: 12, fill: "#64748b" }}
            />
            <Tooltip
              formatter={(value, name) => [formatUnitCost(value, "INR", 4), name]}
              labelFormatter={(label) => `Date: ${label}`}
              contentStyle={{
                borderRadius: "8px",
                border: "1px solid #e2e8f0",
                fontSize: "12.5px",
              }}
            />
            <Legend wrapperStyle={{ fontSize: "12.5px" }} />
            <Line
              yAxisId="left"
              type="monotone"
              dataKey="costPerActiveUser"
              name="Cost / Active User"
              stroke="#dc2626"
              strokeWidth={2.5}
              dot={{ r: 3 }}
            />
            <Line
              yAxisId="right"
              type="monotone"
              dataKey="costPer1kApi"
              name="Cost / 1k API Requests"
              stroke="#2563eb"
              strokeWidth={2.5}
              dot={{ r: 3 }}
            />
            <Line
              yAxisId="left"
              type="monotone"
              dataKey="costPerTx"
              name="Cost / Transaction"
              stroke="#059669"
              strokeWidth={2}
              dot={{ r: 2.5 }}
            />
          </LineChart>
        )}
      </ResponsiveContainer>
    </ChartCard>
  );
}
