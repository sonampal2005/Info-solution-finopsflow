import React, { useCallback, useEffect, useMemo, useState } from "react";
import DashboardLayout from "./components/layout/DashboardLayout";
import FilterBar from "./components/common/FilterBar";
import { EmptyState, ErrorState, LoadingState } from "./components/common/StateFeedback";
import OverviewPage from "./pages/OverviewPage";
import CloudSpendingPage from "./pages/CloudSpendingPage";
import UnitEconomicsPage from "./pages/UnitEconomicsPage";
import ProviderAnalysisPage from "./pages/ProviderAnalysisPage";
import AnomalyDashboardPage from "./pages/AnomalyDashboardPage";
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
import {
  fetchAnomalies,
  fetchFinOpsAnalytics,
  triggerAnomalyDetection,
} from "./services/finopsApi";

const PAGE_META = {
  overview: {
    title: "Executive Overview",
    subtitle: "Multi-cloud spend, Business Unit allocation, and live unit economics",
  },
  spending: {
    title: "Cloud Spending Explorer",
    subtitle: "Daily/monthly expenditure, FOCUS ServiceCategory mix, and account breakdown",
  },
  "unit-economics": {
    title: "Unit Economics",
    subtitle: "Cost per Active User, API Request, and Transaction powered by DuckDB & dbt",
  },
  providers: {
    title: "Provider Analysis",
    subtitle: "Currency-aware AWS vs. Azure comparison and resource-level cost drivers",
  },
  anomalies: {
    title: "Spend Anomaly Alerts",
    subtitle: "Isolation Forest cloud spend anomalies, expected baselines, and alert notifications",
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
  const [granularity, setGranularity] = useState("daily");

  const [apiMode, setApiMode] = useState("loading"); // 'loading' | 'live' | 'error' | 'offline'
  const [apiLoading, setApiLoading] = useState(true);
  const [apiError, setApiError] = useState(null);
  const [liveData, setLiveData] = useState(null);
  const [forceOfflineFallback, setForceOfflineFallback] = useState(false);
  const [reloadToken, setReloadToken] = useState(0);

  const [severityFilter, setSeverityFilter] = useState("ALL");
  const [alertOnly, setAlertOnly] = useState(false);
  const [anomalyData, setAnomalyData] = useState(null);
  const [anomalyLoading, setAnomalyLoading] = useState(true);
  const [anomalyError, setAnomalyError] = useState(null);
  const [anomalyReloadToken, setAnomalyReloadToken] = useState(0);
  const [detectingAnomalies, setDetectingAnomalies] = useState(false);
  const [lastDetectResult, setLastDetectResult] = useState(null);

  const triggerReload = useCallback(() => {
    setForceOfflineFallback(false);
    setReloadToken((n) => n + 1);
    setAnomalyReloadToken((n) => n + 1);
  }, []);

  const triggerAnomalyReload = useCallback(() => {
    setAnomalyReloadToken((n) => n + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setApiLoading(true);
    setApiError(null);

    fetchFinOpsAnalytics(
      { provider: providerFilter, startDate, endDate, granularity },
      controller.signal
    )
      .then((payload) => {
        setLiveData(payload);
        setApiMode("live");
        setApiError(null);
        setForceOfflineFallback(false);
      })
      .catch((err) => {
        if (err.name === "AbortError") return;
        setApiError({
          message: err.message || "FastAPI backend unreachable",
          status: err.status || 0,
        });
        setApiMode("error");
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setApiLoading(false);
        }
      });

    return () => controller.abort();
  }, [providerFilter, startDate, endDate, granularity, reloadToken]);

  useEffect(() => {
    const controller = new AbortController();
    setAnomalyLoading(true);
    setAnomalyError(null);

    fetchAnomalies(
      {
        provider: providerFilter,
        startDate,
        endDate,
        severity: severityFilter,
        alertOnly,
      },
      controller.signal
    )
      .then((payload) => {
        setAnomalyData(payload);
        setAnomalyError(null);
      })
      .catch((err) => {
        if (err.name === "AbortError") return;
        setAnomalyError({
          message: err.message || "Anomaly API unreachable",
          status: err.status || 0,
        });
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setAnomalyLoading(false);
        }
      });

    return () => controller.abort();
  }, [providerFilter, startDate, endDate, severityFilter, alertOnly, anomalyReloadToken]);

  const handleRunAnomalyDetection = useCallback(async () => {
    setDetectingAnomalies(true);
    setLastDetectResult(null);
    try {
      const result = await triggerAnomalyDetection({ retrain: false, notify: true });
      setLastDetectResult(result);
      setAnomalyReloadToken((n) => n + 1);
    } catch (err) {
      setLastDetectResult({
        error: err.message || "Failed to execute anomaly detection scan",
      });
    } finally {
      setDetectingAnomalies(false);
    }
  }, []);

  const effectiveOffline = apiMode === "error" && forceOfflineFallback;

  const filteredSpendSeries = useMemo(() => {
    if (apiMode === "live" && liveData?.trends?.series) {
      return liveData.trends.series.map((r) => ({
        date: r.period,
        awsCost: r.aws_cost,
        azureCost: r.azure_cost,
        totalCost: r.total_cost,
        currency: r.currency,
        anomaly: Boolean(r.is_anomaly),
        activeDays: r.active_days,
      }));
    }
    const filteredDaily = DAILY_CLOUD_SPEND.filter(
      (row) => (!startDate || row.date >= startDate) && (!endDate || row.date <= endDate)
    );
    if (granularity === "monthly" && filteredDaily.length > 0) {
      const awsSum = filteredDaily.reduce((a, r) => a + r.awsCost, 0);
      const azSum = filteredDaily.reduce((a, r) => a + r.azureCost, 0);
      return [
        {
          date: "2026-12",
          awsCost: Number(awsSum.toFixed(2)),
          azureCost: Number(azSum.toFixed(2)),
          totalCost: Number((awsSum + azSum).toFixed(2)),
          currency: "INR",
          anomaly: false,
          activeDays: filteredDaily.length,
        },
      ];
    }
    return filteredDaily;
  }, [apiMode, liveData, startDate, endDate, granularity]);

  const filteredUnitEconomics = useMemo(() => {
    if (apiMode === "live" && liveData?.unitEconomics?.series) {
      return liveData.unitEconomics.series.map((r) => ({
        date: r.date || r.month,
        totalCost: r.total_cloud_spending,
        apiAllocatedCost: r.api_allocated_cost,
        txAllocatedCost: r.transaction_allocated_cost,
        analyticsAllocatedCost: r.analytics_allocated_cost,
        activeUsers: r.active_users ?? r.avg_daily_active_users,
        premiumUsers: r.premium_users ?? r.avg_daily_premium_users,
        apiRequests: r.api_requests,
        transactions: r.successful_transactions,
        costPerActiveUser: r.cost_per_active_user,
        costPerApiRequest: r.cost_per_api_request,
        costPer1kApi: r.cost_per_1k_api_requests,
        costPerTx: r.cost_per_transaction,
        costPerPremiumUser: r.cost_per_premium_user,
      }));
    }
    const daily = DAILY_UNIT_ECONOMICS.filter(
      (row) => (!startDate || row.date >= startDate) && (!endDate || row.date <= endDate)
    );
    if (granularity === "monthly" && daily.length > 0) {
      const totalCost = daily.reduce((a, r) => a + r.totalCost, 0);
      const apiAllocatedCost = daily.reduce((a, r) => a + r.apiAllocatedCost, 0);
      const txAllocatedCost = daily.reduce((a, r) => a + r.txAllocatedCost, 0);
      const analyticsAllocatedCost = daily.reduce((a, r) => a + r.analyticsAllocatedCost, 0);
      const avgDau = daily.reduce((a, r) => a + r.activeUsers, 0) / daily.length;
      const avgPrem = daily.reduce((a, r) => a + r.premiumUsers, 0) / daily.length;
      const apiRequests = daily.reduce((a, r) => a + r.apiRequests, 0);
      const transactions = daily.reduce((a, r) => a + r.transactions, 0);
      return [
        {
          date: "2026-12",
          totalCost,
          apiAllocatedCost,
          txAllocatedCost,
          analyticsAllocatedCost,
          activeUsers: Number(avgDau.toFixed(2)),
          premiumUsers: Number(avgPrem.toFixed(2)),
          apiRequests,
          transactions,
          costPerActiveUser: avgDau > 0 ? totalCost / avgDau : null,
          costPerApiRequest: apiRequests > 0 ? apiAllocatedCost / apiRequests : null,
          costPer1kApi: apiRequests > 0 ? (apiAllocatedCost / apiRequests) * 1000 : null,
          costPerTx: transactions > 0 ? txAllocatedCost / transactions : null,
          costPerPremiumUser: null,
        },
      ];
    }
    return daily;
  }, [apiMode, liveData, startDate, endDate, granularity]);

  const unitEconomicsOverall = useMemo(() => {
    if (apiMode === "live" && liveData?.unitEconomics?.overall?.length) {
      const o = liveData.unitEconomics.overall[0];
      return {
        totalCost: o.total_cloud_spending,
        apiAllocatedCost: o.api_allocated_cost,
        txAllocatedCost: o.transaction_allocated_cost,
        avgDau: o.avg_daily_active_users,
        avgPremium: o.avg_daily_premium_users,
        apiRequests: o.api_requests,
        transactions: o.successful_transactions,
        costPerActiveUser: o.cost_per_active_user,
        costPerApiRequest: o.cost_per_api_request,
        costPer1kApi: o.cost_per_1k_api_requests,
        costPerTx: o.cost_per_transaction,
        costPerPremiumUser: o.cost_per_premium_user,
      };
    }
    if (filteredUnitEconomics.length === 0) return null;
    const totalCost = filteredUnitEconomics.reduce((a, r) => a + r.totalCost, 0);
    const apiAllocatedCost = filteredUnitEconomics.reduce((a, r) => a + r.apiAllocatedCost, 0);
    const txAllocatedCost = filteredUnitEconomics.reduce((a, r) => a + r.txAllocatedCost, 0);
    const avgDau =
      filteredUnitEconomics.reduce((a, r) => a + r.activeUsers, 0) /
      filteredUnitEconomics.length;
    const avgPremium =
      filteredUnitEconomics.reduce((a, r) => a + r.premiumUsers, 0) /
      filteredUnitEconomics.length;
    const apiRequests = filteredUnitEconomics.reduce((a, r) => a + r.apiRequests, 0);
    const transactions = filteredUnitEconomics.reduce((a, r) => a + r.transactions, 0);
    return {
      totalCost,
      apiAllocatedCost,
      txAllocatedCost,
      avgDau,
      avgPremium,
      apiRequests,
      transactions,
      costPerActiveUser: avgDau > 0 ? totalCost / avgDau : null,
      costPerApiRequest: apiRequests > 0 ? apiAllocatedCost / apiRequests : null,
      costPer1kApi: apiRequests > 0 ? (apiAllocatedCost / apiRequests) * 1000 : null,
      costPerTx: transactions > 0 ? txAllocatedCost / transactions : null,
      costPerPremiumUser: null,
    };
  }, [apiMode, liveData, filteredUnitEconomics]);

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

  const categorySpend = useMemo(() => {
    if (apiMode === "live" && liveData?.services?.categories) {
      return liveData.services.categories.map((c) => ({
        name: c.service_category,
        totalCost: c.total_effective_cost,
      }));
    }
    const map = {};
    serviceSpend.forEach((s) => {
      map[s.serviceCategory] = (map[s.serviceCategory] || 0) + s.totalCost;
    });
    return Object.entries(map)
      .map(([name, totalCost]) => ({ name, totalCost: Number(totalCost.toFixed(2)) }))
      .sort((a, b) => b.totalCost - a.totalCost);
  }, [apiMode, liveData, serviceSpend]);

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

  const awsRow = providerSummary.find((p) => p.provider === "AWS");
  const azureRow = providerSummary.find((p) => p.provider === "Azure");
  const activeAlertCount = useMemo(
    () =>
      Number(
        anomalyData?.summary?.currency_totals?.[0]?.alert_triggered_count ??
          (anomalyData?.list?.anomalies || []).filter((a) => a.alert_triggered).length
      ),
    [anomalyData]
  );

  const handleReset = () => {
    setProviderFilter("ALL");
    setStartDate(FINOPS_METADATA.dateRange.start);
    setEndDate(FINOPS_METADATA.dateRange.end);
    setGranularity("daily");
    setSeverityFilter("ALL");
    setAlertOnly(false);
    setForceOfflineFallback(false);
  };

  const handlePreset = (start, end) => {
    setStartDate(start);
    setEndDate(end);
  };

  const meta = PAGE_META[activePage] || PAGE_META.overview;
  const isValidationErr = apiError && (apiError.status === 400 || apiError.status === 422);
  const isEmptyResult =
    !apiLoading &&
    (apiMode === "live" || effectiveOffline) &&
    (activePage === "unit-economics"
      ? filteredUnitEconomics.length === 0
      : filteredSpendSeries.length === 0);

  return (
    <DashboardLayout
      activePage={activePage}
      onNavigate={setActivePage}
      pageTitle={meta.title}
      pageSubtitle={meta.subtitle}
      apiMode={effectiveOffline ? "offline" : apiMode}
      apiLoading={activePage === "anomalies" ? anomalyLoading : apiLoading}
      awsSharePct={awsRow?.sharePct}
      azureSharePct={azureRow?.sharePct}
      alertCount={activeAlertCount}
      onRetryApi={triggerReload}
    >
      <FilterBar
        provider={providerFilter}
        onProviderChange={setProviderFilter}
        startDate={startDate}
        endDate={endDate}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
        granularity={granularity}
        onGranularityChange={setGranularity}
        onPresetSelect={handlePreset}
        onReset={handleReset}
        showProviderFilter={activePage !== "unit-economics"}
        showGranularityToggle={activePage !== "providers" && activePage !== "anomalies"}
      />

      {activePage === "anomalies" ? (
        <AnomalyDashboardPage
          anomalyData={anomalyData}
          loading={anomalyLoading}
          error={anomalyError}
          detecting={detectingAnomalies}
          lastDetectResult={lastDetectResult}
          severityFilter={severityFilter}
          onSeverityChange={setSeverityFilter}
          alertOnly={alertOnly}
          onAlertOnlyChange={setAlertOnly}
          onRunDetection={handleRunAnomalyDetection}
          onRetry={triggerAnomalyReload}
          onResetFilters={handleReset}
          startDate={startDate}
          endDate={endDate}
          providerFilter={providerFilter}
        />
      ) : (
        <>
          {effectiveOffline && (
            <div className="callout-banner callout-info" style={{ padding: "10px 14px" }}>
              <div>
                <strong>Offline Snapshot Mode:</strong> Viewing bundled fallback snapshot while FastAPI is unreachable. Click <strong>Retry API</strong> to reconnect to DuckDB.
              </div>
            </div>
          )}

          {apiLoading && !liveData && !effectiveOffline ? (
            <LoadingState />
          ) : apiMode === "error" && !effectiveOffline ? (
            <ErrorState
              title={isValidationErr ? "Invalid Filter Parameters" : "FastAPI Connection Error"}
              message={
                isValidationErr
                  ? apiError.message
                  : `Could not reach the FastAPI DuckDB backend (${apiError?.message}). Ensure uvicorn is running on port 8000.`
              }
              isValidationError={Boolean(isValidationErr)}
              onRetry={triggerReload}
              onReset={handleReset}
              onUseSnapshot={() => setForceOfflineFallback(true)}
            />
          ) : isEmptyResult ? (
            <EmptyState
              title="No Billing or Activity Data Found"
              message={`No records found between ${startDate || "start"} and ${endDate || "end"} for provider=${providerFilter}.`}
              onReset={handleReset}
            />
          ) : (
            <>
              {activePage === "overview" && (
                <OverviewPage
                  filteredDailySpend={filteredSpendSeries}
                  unitEconomicsOverall={unitEconomicsOverall}
                  businessUnitCosts={businessUnitCosts}
                  serviceSpend={serviceSpend}
                  providerSummary={providerSummary}
                  providerFilter={providerFilter}
                  granularity={granularity}
                />
              )}

              {activePage === "spending" && (
                <CloudSpendingPage
                  filteredDailySpend={filteredSpendSeries}
                  serviceSpend={serviceSpend}
                  categorySpend={categorySpend}
                  accountSpend={accountSpend}
                  providerFilter={providerFilter}
                  granularity={granularity}
                />
              )}

              {activePage === "unit-economics" && (
                <UnitEconomicsPage
                  filteredUnitEconomics={filteredUnitEconomics}
                  unitEconomicsOverall={unitEconomicsOverall}
                  businessUnitCosts={businessUnitCosts}
                  granularity={granularity}
                />
              )}

              {activePage === "providers" && (
                <ProviderAnalysisPage
                  filteredDailySpend={filteredSpendSeries}
                  providerSummary={providerSummary}
                  serviceSpend={serviceSpend}
                  resourceDrivers={resourceDrivers}
                  providerFilter={providerFilter}
                />
              )}
            </>
          )}
        </>
      )}
    </DashboardLayout>
  );
}
