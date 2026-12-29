import React from "react";
import { AlertCircle, Inbox, RefreshCw, RotateCcw } from "lucide-react";

export function LoadingState() {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "18px" }} aria-busy="true">
      <section className="kpi-grid">
        {[1, 2, 3, 4].map((n) => (
          <div className="card" key={n}>
            <div className="skeleton-box" style={{ height: "14px", width: "55%", marginBottom: "14px" }} />
            <div className="skeleton-box" style={{ height: "28px", width: "75%", marginBottom: "10px" }} />
            <div className="skeleton-box" style={{ height: "12px", width: "60%" }} />
          </div>
        ))}
      </section>
      <section className="grid-2">
        {[1, 2].map((n) => (
          <div className="card" key={n}>
            <div className="skeleton-box" style={{ height: "16px", width: "45%", marginBottom: "14px" }} />
            <div className="skeleton-box" style={{ height: "260px", width: "100%" }} />
          </div>
        ))}
      </section>
    </div>
  );
}

export function EmptyState({ title, message, onReset }) {
  return (
    <div className="state-panel" role="status">
      <Inbox size={36} color="#64748b" />
      <h2 className="state-panel-title">{title || "No Matching Billing Records"}</h2>
      <p className="state-panel-text">
        {message ||
          "No DuckDB records matched the selected provider and date range. Try widening your date window or resetting filters."}
      </p>
      {onReset && (
        <div className="state-actions">
          <button type="button" className="btn-primary" onClick={onReset}>
            <RotateCcw size={14} /> Reset Filters
          </button>
        </div>
      )}
    </div>
  );
}

export function ErrorState({
  title,
  message,
  isValidationError = false,
  onRetry,
  onReset,
  onUseSnapshot,
}) {
  return (
    <div className="state-panel state-panel-error" role="alert">
      <AlertCircle size={36} color="#dc2626" />
      <h2 className="state-panel-title">{title || "Unable to Load Dashboard Data"}</h2>
      <p className="state-panel-text">{message}</p>
      <div className="state-actions">
        {isValidationError && onReset && (
          <button type="button" className="btn-primary" onClick={onReset}>
            <RotateCcw size={14} /> Fix Date Filters
          </button>
        )}
        {!isValidationError && onRetry && (
          <button type="button" className="btn-primary" onClick={onRetry}>
            <RefreshCw size={14} /> Retry FastAPI
          </button>
        )}
        {!isValidationError && onUseSnapshot && (
          <button type="button" className="btn-reset" onClick={onUseSnapshot}>
            View Offline Snapshot
          </button>
        )}
      </div>
    </div>
  );
}
