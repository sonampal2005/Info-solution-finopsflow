import React from "react";

export default function ChartCard({ title, subtitle, rightSlot, children }) {
  return (
    <div className="card">
      <div className="chart-header">
        <div>
          <h2 className="chart-title">{title}</h2>
          {subtitle && <p className="chart-subtitle">{subtitle}</p>}
        </div>
        {rightSlot && <div>{rightSlot}</div>}
      </div>
      <div className="chart-body">{children}</div>
    </div>
  );
}
