import React from "react";
import {
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import ChartCard from "../common/ChartCard";
import { formatCurrency, formatPercent } from "../../utils/formatters";

const PROVIDER_COLORS = {
  AWS: "#f59e0b",
  Azure: "#2563eb",
};

export default function ProviderComparisonChart({ awsTotal, azureTotal, currency = "INR" }) {
  const total = awsTotal + azureTotal;
  const chartData = [
    { name: "AWS", value: Number(awsTotal.toFixed(2)), share: total > 0 ? (awsTotal / total) * 100 : 0 },
    { name: "Azure", value: Number(azureTotal.toFixed(2)), share: total > 0 ? (azureTotal / total) * 100 : 0 },
  ].filter((d) => d.value > 0);

  return (
    <ChartCard
      title="AWS vs. Azure Cost Split"
      subtitle="Currency-isolated EffectiveCost comparison for active filters"
    >
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={chartData}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="48%"
            innerRadius={64}
            outerRadius={96}
            paddingAngle={3}
          >
            {chartData.map((entry) => (
              <Cell
                key={entry.name}
                fill={PROVIDER_COLORS[entry.name] || "#64748b"}
              />
            ))}
          </Pie>
          <Tooltip
            formatter={(val, name, props) => [
              `${formatCurrency(val, currency)} (${formatPercent(props?.payload?.share, 1)})`,
              name,
            ]}
            contentStyle={{
              borderRadius: "8px",
              border: "1px solid #e2e8f0",
              fontSize: "12.5px",
            }}
          />
          <Legend
            formatter={(value, entry) =>
              `${value}: ${formatCurrency(entry?.payload?.value, currency)} (${formatPercent(entry?.payload?.share, 1)})`
            }
            wrapperStyle={{ fontSize: "12.5px" }}
          />
        </PieChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
