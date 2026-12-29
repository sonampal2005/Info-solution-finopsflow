import React from "react";
import { Filter } from "lucide-react";

const PRESETS = [
  { label: "Full 14 Days", start: "2026-12-01", end: "2026-12-14" },
  { label: "Week 1 (Dec 1–7)", start: "2026-12-01", end: "2026-12-07" },
  { label: "Week 2 (Dec 8–14)", start: "2026-12-08", end: "2026-12-14" },
  { label: "Dec 10 Spike", start: "2026-12-10", end: "2026-12-10" },
];

export default function FilterBar({
  provider,
  onProviderChange,
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
  granularity = "daily",
  onGranularityChange,
  onPresetSelect,
  onReset,
  showProviderFilter = true,
  showGranularityToggle = true,
}) {
  return (
    <div className="filter-bar">
      <div className="filter-controls">
        <div className="filter-group">
          <Filter size={15} />
          <span style={{ fontWeight: 600 }}>Filters</span>
        </div>

        {showProviderFilter && (
          <div className="filter-group">
            <label htmlFor="provider-select">Provider</label>
            <select
              id="provider-select"
              className="filter-select"
              value={provider}
              onChange={(e) => onProviderChange(e.target.value)}
            >
              <option value="ALL">All Providers (AWS + Azure)</option>
              <option value="AWS">AWS Only</option>
              <option value="Azure">Azure Only</option>
            </select>
          </div>
        )}

        <div className="filter-group">
          <label htmlFor="start-date">From</label>
          <input
            id="start-date"
            type="date"
            className="filter-input"
            value={startDate}
            onChange={(e) => onStartDateChange(e.target.value)}
          />
        </div>

        <div className="filter-group">
          <label htmlFor="end-date">To</label>
          <input
            id="end-date"
            type="date"
            className="filter-input"
            value={endDate}
            onChange={(e) => onEndDateChange(e.target.value)}
          />
        </div>

        {showGranularityToggle && onGranularityChange && (
          <div className="segmented-toggle" role="group" aria-label="Trend Granularity">
            <button
              type="button"
              className={`segmented-btn ${granularity === "daily" ? "active" : ""}`}
              onClick={() => onGranularityChange("daily")}
            >
              Daily
            </button>
            <button
              type="button"
              className={`segmented-btn ${granularity === "monthly" ? "active" : ""}`}
              onClick={() => onGranularityChange("monthly")}
            >
              Monthly
            </button>
          </div>
        )}
      </div>

      <div className="preset-row">
        {onPresetSelect &&
          PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              className="preset-pill"
              onClick={() => onPresetSelect(p.start, p.end)}
            >
              {p.label}
            </button>
          ))}
        <button type="button" className="btn-reset" onClick={onReset}>
          Reset Window
        </button>
      </div>
    </div>
  );
}
