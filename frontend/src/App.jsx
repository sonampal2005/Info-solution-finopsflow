import React, { useCallback, useEffect, useMemo, useState } from "react";
import DashboardLayout from "./components/layout/DashboardLayout";
import FilterBar from "./components/common/FilterBar";
import OverviewPage from "./pages/OverviewPage";
import CloudSpendingPage from "./pages/CloudSpendingPage";
import UnitEconomicsPage from "./pages/UnitEconomicsPage";
import ProviderAnalysisPage from "./pages/ProviderAnalysisPage";
import {
  ACCOUNT_SPEND,
  BUSINESS_UNIT_COSTS,
  DAILY_CLOUD_SPEND,
  DAILY_UNIT_ECONOMICS,
  FINOPS_METADATA,
  PROVIDER_SUMMARY,
  RESOURCE_DRIVERS,
  SERVICE_SPEND,
} from "./data/finopsSnapshot";
import { fetchFinOpsAnalytics } from "./services/finopsApi";

const PAGE_META = {
  overview: {
    title: "Executive Overview",
    subtitle: "Multi-cloud spend, Business Unit allocation, and unit efficiency snapshot",
  },
  spending: {
    title: "Cloud Spending Explorer",
    subtitle: "Daily expenditure, FOCUS ServiceCategory mix, and account breakdown",
  },
  "unit-economics": {
    title: "Unit Economics",
    subtitle: "Cost per Active User, API Request, and Transaction powered by dbt marts",
  },
  providers: {
    title: "Provider Analysis",
    subtitle: "Currency-aware AWS vs. Azure comparison and resource-level cost drivers",
  },
};

const BU_COLORS = {
  "Data & Analytics": "#6366f1",
  "Core Platform & API": "#0ea5e9",
  "Commerce & Checkout": "#10b981",
};

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [providerFilter, setProviderFilter] = useState("ALL");
  const [startDate, setStartDate] = useState(FINOPS_METADATA.dateRange.start);
  const [endDate, setEndDate] = useState(FINOPS_METADATA.dateRange.end);

  const [apiMode, setApiMode] = useState("offline");
  const [apiLoading, setApiLoading] = useState(false);
  const [apiError, setApiError] = useState(null);
  const [liveData, setLiveData] = useState(null);
  const [reloadToken, setReloadToken] = useState(0);

  const triggerReload = useCallback(() => setReloadToken((n) => n + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    setApiLoading(true);

    fetchFinOpsAnalytics(
      { provider: providerFilter, startDate, endDate },
      controller.signal
    )
      .then((payload) => {
        setLiveData(payload);
        setApiMode("live");
        setApiError(null);
      })
      .catch((err) => {
        if (err.name === "AbortError") return;
        setApiMode("offline");
        setApiError(err.message || "FastAPI server unreachable");
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setApiLoading(false);
        }
      });

    return () => controller.abort();
  }, [providerFilter, startDate, endDate, reloadToken]);

  const filteredDailySpend = useMemo(() => {
    if (apiMode === "live" && liveData?.trends?.series) {
      return liveData.trends.series.map((r) => ({
        date: r.period,
        awsCost: r.aws_cost,
        azureCost: r.azure_cost,
        totalCost: r.total_cost,
        currency: r.currency,
        anomaly: Boolean(r.is_anomaly),
      }));
    }
    return DAILY_CLOUD_SPEND.filter(
      (row) => row.date >= startDate && row.date <= endDate
    );
  }, [apiMode, liveData, startDate, endDate]);

  const filteredUnitEconomics = useMemo(() => {
    if (apiMode === "live" && liveData?.unitEconomics?.daily) {
      return liveData.unitEconomics.daily.map((r) => ({
        date: r.date,
        totalCost: r.total_cloud_spending,
        apiAllocatedCost: r.api_allocated_cost,
        txAllocatedCost: r.transaction_allocated_cost,
        analyticsAllocatedCost: r.analytics_allocated_cost,
        activeUsers: r.active_users,
        premiumUsers: r.premium_users,
        apiRequests: r.api_requests,
        transactions: r.successful_transactions,
        costPerActiveUser: r.cost_per_active_user,
        costPer1kApi: r.cost_per_1k_api_requests,
        costPerTx: r.cost_per_transaction,
        costPerPremiumUser: r.cost_per_premium_user,
      }));
    }
    return DAILY_UNIT_ECONOMICS.filter(
      (row) => row.date >= startDate && row.date <= endDate
    );
  }, [apiMode, liveData, startDate, endDate]);

  const businessUnitCosts = useMemo(() => {
    if (apiMode === "live" && liveData?.summary?.business_unit_breakdown) {
      return liveData.summary.business_unit_breakdown.map((b) => ({
        businessUnit: b.business_unit,
        directCost: b.direct_cost,
        sharedCost: b.shared_cost,
        totalCost: b.total_cost,
        sharePct: b.share_pct,
        color: BU_COLORS[b.business_unit] || "#64748b",
      }));
    }
    return BUSINESS_UNIT_COSTS;
  }, [apiMode, liveData]);

  const serviceSpend = useMemo(() => {
    if (apiMode === "live" && liveData?.services?.services) {
      return liveData.services.services.map((s) => ({
        provider: s.provider_name,
        serviceName: s.service_name,
        serviceCategory: s.service_category,
        lineItems: s.line_items,
        totalCost: s.total_effective_cost,
        shareOfProviderPct: s.share_of_provider_pct,
        currency: s.currency,
      }));
    }
    return SERVICE_SPEND.filter(
      (s) => providerFilter === "ALL" || s.provider === providerFilter
    );
  }, [apiMode, liveData, providerFilter]);

  const accountSpend = useMemo(() => {
    if (apiMode === "live" && liveData?.services?.accounts) {
      return liveData.services.accounts.map((a) => ({
        provider: a.provider_name,
        accountId: a.billing_account_id,
        services: a.service_count,
        lineItems: a.line_items,
        totalCost: a.total_effective_cost,
        shareOfProviderPct: a.share_of_provider_pct,
        currency: a.currency,
      }));
    }
    return ACCOUNT_SPEND.filter(
      (a) => providerFilter === "ALL" || a.provider === providerFilter
    );
  }, [apiMode, liveData, providerFilter]);

  const providerSummary = useMemo(() => {
    if (apiMode === "live" && liveData?.providers?.providers) {
      return liveData.providers.providers.map((p) => ({
        provider: p.provider_name,
        publisher: p.publisher_name,
        accounts: p.accounts,
        services: p.services,
        lineItems: p.line_items,
        totalCost: p.total_effective_cost,
        avgDailyCost: p.avg_daily_cost,
        peakDailyCost: p.peak_daily_cost,
        sharePct: p.share_of_currency_pct,
        currency: p.currency,
      }));
    }
    return PROVIDER_SUMMARY.filter(
      (p) => providerFilter === "ALL" || p.provider === providerFilter
    );
  }, [apiMode, liveData, providerFilter]);

  const resourceDrivers = useMemo(() => {
    if (apiMode === "live" && liveData?.providers?.resource_drivers) {
      return liveData.providers.resource_drivers.map((r) => ({
        provider: r.provider_name,
        serviceName: r.service_name,
        resourceId: r.resource_id,
        businessUnit: r.resource_id === "Unallocated" ? "Shared Infrastructure" : "Dedicated / Mapped",
        totalCost: r.total_effective_cost,
        note: `Peak daily: ₹${Number(r.peak_daily_cost).toLocaleString("en-IN")}`,
      }));
    }
    return RESOURCE_DRIVERS.filter(
      (r) => providerFilter === "ALL" || r.provider === providerFilter
    );
  }, [apiMode, liveData, providerFilter]);

  const handleReset = () => {
    setProviderFilter("ALL");
    setStartDate(FINOPS_METADATA.dateRange.start);
    setEndDate(FINOPS_METADATA.dateRange.end);
  };

  const meta = PAGE_META[activePage] || PAGE_META.overview;

  return (
    <DashboardLayout
      activePage={activePage}
      onNavigate={setActivePage}
      pageTitle={meta.title}
      pageSubtitle={meta.subtitle}
      apiMode={apiMode}
      apiLoading={apiLoading}
      onRetryApi={triggerReload}
    >
      {apiMode === "offline" && apiError && (
        <div className="callout-banner callout-info" style={{ padding: "10px 14px" }}>
          <div>
            <strong>Offline Snapshot Mode:</strong> Could not reach FastAPI backend ({apiError}). Start it with{" "}
            <code>uvicorn backend.main:app --port 8000</code> and click <strong>Retry API</strong> for live DuckDB queries.
          </div>
        </div>
      )}

      <FilterBar
        provider={providerFilter}
        onProviderChange={setProviderFilter}
        startDate={startDate}
        endDate={endDate}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
        onReset={handleReset}
        showProviderFilter={activePage !== "unit-economics"}
      />

      {activePage === "overview" && (
        <OverviewPage
          filteredDailySpend={filteredDailySpend}
          filteredUnitEconomics={filteredUnitEconomics}
          businessUnitCosts={businessUnitCosts}
          serviceSpend={serviceSpend}
          providerFilter={providerFilter}
        />
      )}

      {activePage === "spending" && (
        <CloudSpendingPage
          filteredDailySpend={filteredDailySpend}
          serviceSpend={serviceSpend}
          accountSpend={accountSpend}
          providerFilter={providerFilter}
        />
      )}

      {activePage === "unit-economics" && (
        <UnitEconomicsPage
          filteredUnitEconomics={filteredUnitEconomics}
          businessUnitCosts={businessUnitCosts}
        />
      )}

      {activePage === "providers" && (
        <ProviderAnalysisPage
          filteredDailySpend={filteredDailySpend}
          providerSummary={providerSummary}
          serviceSpend={serviceSpend}
          resourceDrivers={resourceDrivers}
          providerFilter={providerFilter}
        />
      )}
    </DashboardLayout>
  );
}
