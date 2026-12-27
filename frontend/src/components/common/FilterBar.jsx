import React from "react";
import { Filter } from "lucide-react";

export default function FilterBar({
  provider,
  onProviderChange,
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
  onReset,
  showProviderFilter = true,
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
            min="2026-12-01"
            max={endDate}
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
            min={startDate}
            max="2026-12-14"
            value={endDate}
            onChange={(e) => onEndDateChange(e.target.value)}
          />
        </div>
      </div>

      <button type="button" className="btn-reset" onClick={onReset}>
        Reset Window
      </button>
    </div>
  );
}
