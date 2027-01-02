import React, { useState } from "react";
import { AlertTriangle, Menu, RefreshCw } from "lucide-react";
import Sidebar from "./Sidebar";

export default function DashboardLayout({
  activePage,
  onNavigate,
  pageTitle,
  pageSubtitle,
  apiMode,
  apiLoading,
  awsSharePct,
  azureSharePct,
  alertCount = 0,
  onRetryApi,
  children,
}) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={onNavigate}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        alertCount={alertCount}
      />

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={20} />
            </button>
            <div>
              <h1 className="page-title">{pageTitle}</h1>
              <p className="page-subtitle">{pageSubtitle}</p>
            </div>
          </div>

          <div className="topbar-badges">
            <span
              className={`badge ${
                apiMode === "live"
                  ? "badge-success"
                  : apiMode === "error"
                  ? "badge-warn"
                  : "badge-warn"
              }`}
            >
              {apiLoading
                ? "Loading DuckDB..."
                : apiMode === "live"
                ? "Live FastAPI + DuckDB"
                : apiMode === "error"
                ? "Filter / API Error"
                : "Offline Snapshot"}
            </span>
            {apiMode !== "live" && onRetryApi && (
              <button
                type="button"
                className="btn-reset"
                onClick={onRetryApi}
                title="Reconnect to FastAPI backend"
                style={{ display: "inline-flex", alignItems: "center", gap: "5px" }}
              >
                <RefreshCw size={12} /> Retry API
              </button>
            )}
            {alertCount > 0 && (
              <button
                type="button"
                className="badge badge-critical"
                onClick={() => onNavigate("anomalies")}
                style={{ cursor: "pointer" }}
                title="View active cloud spend alerts"
              >
                <AlertTriangle size={12} /> {alertCount} Active Alert{alertCount > 1 ? "s" : ""}
              </button>
            )}
            {awsSharePct !== null && awsSharePct !== undefined && (
              <span className="badge badge-aws">AWS {awsSharePct.toFixed(1)}%</span>
            )}
            {azureSharePct !== null && azureSharePct !== undefined && (
              <span className="badge badge-azure">Azure {azureSharePct.toFixed(1)}%</span>
            )}
            <span className="badge">Currency: INR</span>
          </div>
        </header>

        <main className="content-container">{children}</main>
      </div>
    </div>
  );
}
