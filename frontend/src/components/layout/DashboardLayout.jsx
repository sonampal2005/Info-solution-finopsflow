import React, { useState } from "react";
import { Menu, RefreshCw } from "lucide-react";
import Sidebar from "./Sidebar";

export default function DashboardLayout({
  activePage,
  onNavigate,
  pageTitle,
  pageSubtitle,
  apiMode,
  apiLoading,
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
                apiMode === "live" ? "badge-success" : "badge-warn"
              }`}
            >
              {apiLoading
                ? "Syncing DuckDB..."
                : apiMode === "live"
                ? "Live FastAPI + DuckDB"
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
            <span className="badge badge-aws">AWS 69.9%</span>
            <span className="badge badge-azure">Azure 30.1%</span>
            <span className="badge">Currency: INR</span>
          </div>
        </header>

        <main className="content-container">{children}</main>
      </div>
    </div>
  );
}
