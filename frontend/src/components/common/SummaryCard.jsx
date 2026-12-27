import React from "react";

export default function SummaryCard({
  title,
  value,
  subtitle,
  badgeText,
  badgeVariant = "default",
  icon: Icon,
  muted = false,
  iconBg = "#eff6ff",
  iconColor = "#2563eb",
}) {
  const badgeClass =
    badgeVariant === "success"
      ? "badge badge-success"
      : badgeVariant === "warn"
      ? "badge badge-warn"
      : "badge";

  return (
    <div className="card">
      <div className="summary-card-top">
        <span className="summary-card-title">{title}</span>
        {Icon && (
          <div
            className="summary-icon"
            style={{ background: iconBg, color: iconColor }}
          >
            <Icon size={17} />
          </div>
        )}
      </div>

      <p className={`summary-value tabular ${muted ? "muted" : ""}`}>{value}</p>

      <div className="summary-footer">
        <span>{subtitle}</span>
        {badgeText && <span className={badgeClass}>{badgeText}</span>}
      </div>
    </div>
  );
}
