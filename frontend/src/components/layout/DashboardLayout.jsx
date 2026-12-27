import React, { useState } from "react";
import { Menu } from "lucide-react";
import Sidebar from "./Sidebar";

export default function DashboardLayout({
  activePage,
  onNavigate,
  pageTitle,
  pageSubtitle,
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
            <span className="badge badge-aws">AWS 69.9%</span>
            <span className="badge badge-azure">Azure 30.1%</span>
            <span className="badge badge-success">Currency: INR</span>
          </div>
        </header>

        <main className="content-container">{children}</main>
      </div>
    </div>
  );
}
