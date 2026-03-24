function formatPercent(value) {
  return `${Number(value || 0).toFixed(1)}%`;
}

export default function CsatItbdTable({ rows }) {
  return (
    <section className="glass-panel p-5 overflow-x-auto">
      <h3 className="text-lg font-semibold text-text-primary">Engineer Breakdown</h3>
      <p className="text-xs text-text-muted mb-4">Sorted by CSAT percentage in descending order</p>

      {!rows.length ? (
        <div className="rounded-xl border border-dashed border-glass-border/70 px-4 py-10 text-center text-sm text-text-muted">
          No engineer-level CSAT survey data is available for this period.
        </div>
      ) : (
        <table className="min-w-full text-sm">
          <thead>
            <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
              <th className="px-3 py-2">Engineer Name</th>
              <th className="px-3 py-2">Positive</th>
              <th className="px-3 py-2">Neutral</th>
              <th className="px-3 py-2">Negative</th>
              <th className="px-3 py-2">Total</th>
              <th className="px-3 py-2">CSAT %</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.identifier || row.fullName || row.engineerName} className="border-b border-glass-border/60">
                <td className="px-3 py-2 font-medium text-text-primary">{row.engineerName}</td>
                <td className="px-3 py-2 text-emerald-400">{row.positiveCount}</td>
                <td className="px-3 py-2 text-amber-400">{row.neutralCount}</td>
                <td className="px-3 py-2 text-red-400">{row.negativeCount}</td>
                <td className="px-3 py-2 text-text-secondary">{row.totalSurveys}</td>
                <td className="px-3 py-2 font-semibold text-text-primary">{formatPercent(row.csatScore)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
