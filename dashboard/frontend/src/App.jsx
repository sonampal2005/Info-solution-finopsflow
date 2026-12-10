// DUMMY PLACEHOLDER — Week 3-4: FinOpsFlow Executive Dashboard
// Replace static placeholder metrics with live FastAPI / DuckDB / ClickHouse responses.

const DUMMY_KPIS = [
  { label: 'Total Cloud Spend', value: '₹10,00,000', sub: 'Placeholder monthly figure' },
  { label: 'Cost Per Active User', value: '₹10.00', sub: '50,000 DAU (dummy)' },
  { label: 'Cost Per API Request', value: '₹0.20', sub: '50,000 req/day (dummy)' },
  { label: 'Active Anomalies', value: '1', sub: 'Spike detected (dummy)' },
]

export default function App() {
  return (
    <main className="container">
      <header className="header">
        <h1>FinOpsFlow</h1>
        <p>Cloud Cost Intelligence &amp; Unit Economics Engine (Placeholder UI)</p>
      </header>

      <section className="kpi-grid">
        {DUMMY_KPIS.map((kpi) => (
          <article key={kpi.label} className="card">
            <h2>{kpi.label}</h2>
            <p className="value">{kpi.value}</p>
            <span className="sub">{kpi.sub}</span>
          </article>
        ))}
      </section>

      <section className="placeholder-panels">
        <div className="panel">Sankey Spend Flow (Week 4 Placeholder)</div>
        <div className="panel">Monthly Variance Waterfall Chart (Week 4 Placeholder)</div>
      </section>
    </main>
  )
}
