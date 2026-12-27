import React, { useMemo, useState } from "react";
import DashboardLayout from "./components/layout/DashboardLayout";
import FilterBar from "./components/common/FilterBar";
import OverviewPage from "./pages/OverviewPage";
import CloudSpendingPage from "./pages/CloudSpendingPage";
import UnitEconomicsPage from "./pages/UnitEconomicsPage";
import ProviderAnalysisPage from "./pages/ProviderAnalysisPage";
import {
  DAILY_CLOUD_SPEND,
  DAILY_UNIT_ECONOMICS,
  FINOPS_METADATA,
} from "./data/finopsSnapshot";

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

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [providerFilter, setProviderFilter] = useState("ALL");
  const [startDate, setStartDate] = useState(FINOPS_METADATA.dateRange.start);
  const [endDate, setEndDate] = useState(FINOPS_METADATA.dateRange.end);

  const filteredDailySpend = useMemo(
    () =>
      DAILY_CLOUD_SPEND.filter(
        (row) => row.date >= startDate && row.date <= endDate
      ),
    [startDate, endDate]
  );

  const filteredUnitEconomics = useMemo(
    () =>
      DAILY_UNIT_ECONOMICS.filter(
        (row) => row.date >= startDate && row.date <= endDate
      ),
    [startDate, endDate]
  );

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
    >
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
          providerFilter={providerFilter}
        />
      )}

      {activePage === "spending" && (
        <CloudSpendingPage
          filteredDailySpend={filteredDailySpend}
          providerFilter={providerFilter}
        />
      )}

      {activePage === "unit-economics" && (
        <UnitEconomicsPage filteredUnitEconomics={filteredUnitEconomics} />
      )}

      {activePage === "providers" && (
        <ProviderAnalysisPage
          filteredDailySpend={filteredDailySpend}
          providerFilter={providerFilter}
        />
      )}
    </DashboardLayout>
  );
}
