import React from "react";
import {
  Activity,
  BarChart3,
  Cloud,
  DollarSign,
  Layers,
  ShieldCheck,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: BarChart3 },
  { id: "spending", label: "Cloud Spending", icon: DollarSign },
  { id: "unit-economics", label: "Unit Economics", icon: Activity },
  { id: "providers", label: "Provider Analysis", icon: Cloud },
];

export default function Sidebar({ activePage, onNavigate, isOpen, onClose }) {
  return (
    <>
      <div
        className={`sidebar-backdrop ${isOpen ? "open" : ""}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className={`sidebar ${isOpen ? "open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">
            <Layers size={20} />
          </div>
          <div>
            <div className="brand-title">FinOpsFlow</div>
            <div className="brand-subtitle">Cloud Cost &amp; Unit Economics</div>
          </div>
        </div>

        <div className="sidebar-section-label">Analytics</div>
        <nav className="sidebar-nav" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-item ${isActive ? "active" : ""}`}
                onClick={() => {
                  onNavigate(item.id);
                  onClose();
                }}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <span className="sidebar-pill">
            <ShieldCheck size={13} />
            FOCUS 1.0 • 258 dbt Tests
          </span>
          <div>Engine: DuckDB + PyArrow</div>
          <div>Window: Dec 1 – Dec 14, 2026</div>
        </div>
      </aside>
    </>
  );
}
