import React from "react";
import {
  AlertTriangle,
  Bell,
  Cloud,
  DollarSign,
  Radar,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import SummaryCard from "../components/common/SummaryCard";
import DataTable from "../components/common/DataTable";
import ChartCard from "../components/common/ChartCard";
import { EmptyState, ErrorState, LoadingState } from "../components/common/StateFeedback";
import AnomalySpikeComparisonChart, {
  buildResourceSpikeSeries,
} from "../components/charts/AnomalySpikeComparisonChart";
import {
  formatCurrency,
  formatInteger,
  formatPercent,
} from "../utils/formatters";

function SeverityBadge({ severity }) {
  const sev = String(severity || "normal").toLowerCase();
  const cls =
    sev === "critical"
      ? "badge badge-critical"
      : sev === "high"
      ? "badge badge-high"
      : "badge badge-medium";
  return <span className={cls}>{sev.toUpperCase()}</span>;
}

export default function AnomalyDashboardPage({
  anomalyData,
  loading,
  error,
  detecting,
  lastDetectResult,
  severityFilter,
  onSeverityChange,
  alertOnly,
  onAlertOnlyChange,
  onRunDetection,
  onRetry,
  onResetFilters,
  startDate,
  endDate,
  providerFilter,
}) {
  if (loading && !anomalyData) {
    return <LoadingState />;
  }

  if (error) {
    const isValidationErr = error.status === 400 || error.status === 422;
    return (
      <ErrorState
        title={isValidationErr ? "Invalid Anomaly Filter Parameters" : "Anomaly API Connection Error"}
        message={
          isValidationErr
            ? error.message
            : `Could not retrieve anomalies from FastAPI (${error.message}). Ensure uvicorn is running on port 8000.`
        }
        isValidationError={isValidationErr}
        onRetry={onRetry}
        onReset={onResetFilters}
      />
    );
  }

  const anomalies = anomalyData?.list?.anomalies || [];
  const summary = anomalyData?.summary || {};
  const currencyTotals = summary.currency_totals?.[0] || null;
  const byProvider = summary.by_provider || [];
  const awsStats = byProvider.find((p) => p.provider_name === "AWS");
  const azureStats = byProvider.find((p) => p.provider_name === "Azure");

  const activeAlerts = anomalies.filter((a) => a.alert_triggered);
  const resourceSpikes = buildResourceSpikeSeries(anomalies);
  const currency = currencyTotals?.currency || anomalies[0]?.billing_currency || "INR";

  const filteredAnomalousCost = anomalies.reduce(
    (acc, a) => acc + Number(a.actual_cost || 0),
    0
  );
  const peakScore = anomalies.reduce(
    (max, a) => Math.max(max, Number(a.anomaly_score || 0)),
    0
  );

  return (
    <>
      <div className="card anomaly-toolbar">
        <div className="anomaly-toolbar-left">
          <div className="filter-group">
            <label htmlFor="severity-select">Severity</label>
            <select
              id="severity-select"
              className="filter-select"
              value={severityFilter}
              onChange={(e) => onSeverityChange(e.target.value)}
            >
              <option value="ALL">All Severities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
            </select>
          </div>

          <label className="checkbox-pill">
            <input
              type="checkbox"
              checked={alertOnly}
              onChange={(e) => onAlertOnlyChange(e.target.checked)}
            />
            <span>Actionable Alerts Only</span>
          </label>
        </div>

        <div className="anomaly-toolbar-actions">
          <button
            type="button"
            className="btn-primary"
            onClick={onRunDetection}
            disabled={detecting}
          >
            <Radar size={15} />
            {detecting ? "Scanning DuckDB..." : "Run Anomaly Scan"}
          </button>
          <button
            type="button"
            className="btn-reset"
            onClick={onRetry}
            disabled={loading}
            style={{ display: "inline-flex", alignItems: "center", gap: "5px" }}
          >
            <RefreshCw size={13} /> Refresh
          </button>
        </div>
      </div>

      {lastDetectResult && (
        <div
          className={`callout-banner ${
            lastDetectResult.error
              ? "callout-danger"
              : lastDetectResult.alerts_triggered > 0
              ? "callout-warn"
              : "callout-info"
          }`}
          role="status"
        >
          <Bell size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
          <div>
            {lastDetectResult.error ? (
              <>
                <strong>Detection Scan Failed:</strong> {lastDetectResult.error}
              </>
            ) : (
              <>
                <strong>Detection Scan Complete:</strong> Evaluated{" "}
                <strong>{formatInteger(lastDetectResult.records_evaluated)}</strong> billing records,
                detected <strong>{formatInteger(lastDetectResult.anomalies_detected)}</strong> anomalies (
                {formatInteger(lastDetectResult.anomalies_inserted)} new,{" "}
                {formatInteger(lastDetectResult.anomalies_updated)} updated), raised{" "}
                <strong>{formatInteger(lastDetectResult.alerts_triggered)}</strong> alert(s). Webhook:{" "}
                <code>
                  {lastDetectResult.webhook?.status} ({lastDetectResult.webhook?.reason})
                </code>
                .
              </>
            )}
          </div>
        </div>
      )}

      {activeAlerts.length > 0 && (
        <section className="alert-stack" aria-label="Active Spend Anomaly Notifications">
          {activeAlerts.map((alert) => {
            const expected = Number(alert.rolling_avg_7d ?? alert.previous_day_cost ?? 0);
            const actual = Number(alert.actual_cost ?? 0);
            const variance = actual - expected;
            return (
              <div key={alert.anomaly_id} className="callout-banner callout-danger" role="alert">
                <AlertTriangle size={19} style={{ flexShrink: 0, marginTop: "2px" }} />
                <div style={{ flex: 1 }}>
                  <div className="alert-header-row">
                    <strong>
                      Active Alert • {alert.provider_name} {alert.service_name} ({alert.billing_date})
                    </strong>
                    <div className="alert-badge-group">
                      <SeverityBadge severity={alert.severity} />
                      <span className="badge">
                        Webhook: {alert.webhook_notified ? "Notified" : alert.webhook_status || "Pending"}
                      </span>
                    </div>
                  </div>
                  <div style={{ marginTop: "4px" }}>
                    {alert.alert_reason} Expected baseline:{" "}
                    <strong>{formatCurrency(expected, alert.billing_currency)}</strong> vs. Actual:{" "}
                    <strong>{formatCurrency(actual, alert.billing_currency)}</strong> (
                    <span className="delta-up">
                      +{formatCurrency(variance, alert.billing_currency)}
                    </span>
                    ) on <code>{alert.resource_id}</code>.
                  </div>
                </div>
              </div>
            );
          })}
        </section>
      )}

      <section className="kpi-grid">
        <SummaryCard
          title="Detected Anomalies"
          value={formatInteger(anomalies.length)}
          subtitle={
            currencyTotals
              ? `${formatInteger(activeAlerts.length)} actionable alert(s) • ${formatInteger(currencyTotals.total_anomalies)} in window`
              : "Filtered DuckDB anomaly rows"
          }
          badgeText={activeAlerts.length > 0 ? `${activeAlerts.length} Alert` : "Clear"}
          badgeVariant={activeAlerts.length > 0 ? "warn" : "success"}
          icon={ShieldAlert}
          iconBg="#fef2f2"
          iconColor="#dc2626"
        />
        <SummaryCard
          title="Anomalous Spend (INR)"
          value={formatCurrency(filteredAnomalousCost, currency)}
          subtitle={
            currencyTotals
              ? `Alert spend: ${formatCurrency(currencyTotals.alert_anomalous_cost, currency)}`
              : "Sum of anomalous daily costs"
          }
          icon={DollarSign}
          iconBg="#fffbeb"
          iconColor="#d97706"
        />
        <SummaryCard
          title="Peak Anomaly Score"
          value={anomalies.length > 0 ? peakScore.toFixed(4) : "0.0000"}
          subtitle={
            currencyTotals?.latest_anomaly_date
              ? `Latest anomaly: ${currencyTotals.latest_anomaly_date}`
              : "Isolation Forest score"
          }
          badgeText={peakScore >= 0.08 ? "Critical" : "Monitored"}
          badgeVariant={peakScore >= 0.08 ? "warn" : "default"}
          icon={TrendingUp}
          iconBg="#eef2ff"
          iconColor="#4f46e5"
        />
        <SummaryCard
          title="Provider Anomaly Split"
          value={`AWS ${awsStats?.anomaly_count ?? 0} • Azure ${azureStats?.anomaly_count ?? 0}`}
          subtitle={
            awsStats || azureStats
              ? `AWS ${formatCurrency(awsStats?.total_anomalous_cost ?? 0, currency)} • Azure ${formatCurrency(azureStats?.total_anomalous_cost ?? 0, currency)}`
              : "No anomalies in window"
          }
          icon={Cloud}
          iconBg="#eff6ff"
          iconColor="#2563eb"
        />
      </section>

      {anomalies.length === 0 ? (
        <EmptyState
          title="No Anomalies Found for Selected Filters"
          message={`No stored anomalies matched ${startDate || "start"} to ${endDate || "end"} (provider=${providerFilter}, severity=${severityFilter}, alertOnly=${alertOnly}).`}
          onReset={onResetFilters}
        />
      ) : (
        <>
          <section className="grid-2-wide">
            <AnomalySpikeComparisonChart anomalies={anomalies} />

            <ChartCard
              title="Resource Spike Variance Summary"
              subtitle="Actual vs. expected 7-day baseline per flagged resource"
            >
              <div className="spike-card-list">
                {resourceSpikes.map((spike) => {
                  const isIncrease = spike.varianceAmount > 0;
                  return (
                    <div key={spike.id} className="spike-item">
                      <div className="spike-item-top">
                        <div>
                          <strong>
                            {spike.provider} • {spike.serviceName}
                          </strong>
                          <div className="spike-resource-id">
                            <code>{spike.resourceId}</code>
                          </div>
                        </div>
                        <SeverityBadge severity={spike.severity} />
                      </div>
                      <div className="spike-metrics-row tabular">
                        <div>
                          <span className="spike-label">Expected</span>
                          <div>{formatCurrency(spike.expectedCost, spike.currency)}</div>
                        </div>
                        <div>
                          <span className="spike-label">Actual</span>
                          <div>
                            <strong>{formatCurrency(spike.actualCost, spike.currency)}</strong>
                          </div>
                        </div>
                        <div>
                          <span className="spike-label">Variance</span>
                          <div className={isIncrease ? "delta-up" : "delta-down"}>
                            {isIncrease ? "+" : ""}
                            {formatCurrency(spike.varianceAmount, spike.currency)} (
                            {spike.costChangePct > 0 ? "+" : ""}
                            {formatPercent(spike.costChangePct, 1)})
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </ChartCard>
          </section>

          <DataTable
            title="Anomaly Detection History"
            subtitle="Persisted Isolation Forest detections from DuckDB (filtered by date, provider, and severity)"
            rows={anomalies}
            rowKey={(r) => r.anomaly_id}
            highlightRow={(r) => Boolean(r.alert_triggered)}
            columns={[
              { key: "billing_date", label: "Date" },
              {
                key: "provider_name",
                label: "Provider",
                render: (r) => (
                  <span
                    className={`badge ${
                      r.provider_name === "AWS" ? "badge-aws" : "badge-azure"
                    }`}
                  >
                    <Cloud size={12} /> {r.provider_name}
                  </span>
                ),
              },
              { key: "service_name", label: "Service" },
              {
                key: "resource_id",
                label: "Resource",
                render: (r) => <code>{r.resource_id}</code>,
              },
              {
                key: "rolling_avg_7d",
                label: "Expected (7D Avg)",
                align: "right",
                render: (r) => formatCurrency(r.rolling_avg_7d, r.billing_currency),
              },
              {
                key: "actual_cost",
                label: "Actual Cost",
                align: "right",
                render: (r) => (
                  <strong>{formatCurrency(r.actual_cost, r.billing_currency)}</strong>
                ),
              },
              {
                key: "cost_change_pct",
                label: "DoD Change",
                align: "right",
                render: (r) => (
                  <span className={r.cost_change_pct > 0 ? "delta-up" : "delta-down"}>
                    {r.cost_change_pct > 0 ? "+" : ""}
                    {formatPercent(r.cost_change_pct, 1)}
                  </span>
                ),
              },
              {
                key: "anomaly_score",
                label: "Score",
                align: "right",
                render: (r) => Number(r.anomaly_score).toFixed(4),
              },
              {
                key: "severity",
                label: "Severity",
                render: (r) => <SeverityBadge severity={r.severity} />,
              },
              {
                key: "alert_triggered",
                label: "Alert / Notification",
                render: (r) =>
                  r.alert_triggered ? (
                    <span className="badge badge-critical">
                      Alert • {r.webhook_notified ? "Sent" : r.webhook_status || "Triggered"}
                    </span>
                  ) : (
                    <span className="badge">Suppressed</span>
                  ),
              },
            ]}
          />
        </>
      )}
    </>
  );
}
