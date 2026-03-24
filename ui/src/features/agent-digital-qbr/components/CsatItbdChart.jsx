import {
  ResponsiveContainer,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from 'recharts';

const RATING_COLORS = {
  positive: '#10b981',
  neutral: '#f59e0b',
  negative: '#ef4444',
};

function truncateEngineerName(value) {
  const label = String(value || '');
  if (label.length <= 16) return label;
  return `${label.slice(0, 13)}...`;
}

function CsatItbdTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;

  const row = payload[0]?.payload;
  return (
    <div
      className="rounded-xl border px-3 py-2 text-sm shadow-xl"
      style={{
        backgroundColor: 'var(--color-bg-secondary)',
        borderColor: 'var(--color-glass-border-val)',
        color: 'var(--color-text-main)',
      }}
    >
      <p className="font-semibold text-text-primary">{label}</p>
      <p className="text-emerald-400">Positive: {row?.positive ?? 0}</p>
      <p className="text-amber-400">Neutral: {row?.neutral ?? 0}</p>
      <p className="text-red-400">Negative: {row?.negative ?? 0}</p>
      <p className="mt-1 text-text-secondary">Total: {row?.total ?? 0}</p>
      <p className="text-text-secondary">CSAT: {row?.csatPercent ?? 0}%</p>
    </div>
  );
}

export default function CsatItbdChart({ data, title = 'CSAT - ITBD', subtitle = 'Survey counts by engineer' }) {
  if (!data.length) {
    return (
      <section className="glass-panel p-5">
        <h3 className="text-lg font-semibold text-text-primary">{title}</h3>
        <p className="text-xs text-text-muted">{subtitle}</p>
        <div className="mt-4 rounded-xl border border-dashed border-glass-border/70 px-4 py-10 text-center text-sm text-text-muted">
          No engineer-level CSAT survey data is available for this period.
        </div>
      </section>
    );
  }

  const minChartWidth = Math.max(720, data.length * 84);

  return (
    <section className="glass-panel p-5">
      <h3 className="text-lg font-semibold text-text-primary">{title}</h3>
      <p className="text-xs text-text-muted">{subtitle}</p>
      <div className="mt-4 overflow-x-auto">
        <div className="h-80" style={{ minWidth: `${minChartWidth}px` }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 12, right: 20, left: 0, bottom: 56 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--color-glass-border-val)" />
              <XAxis
                dataKey="engineerName"
                interval={0}
                angle={-24}
                textAnchor="end"
                height={72}
                tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }}
                tickFormatter={truncateEngineerName}
              />
              <YAxis allowDecimals={false} tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
              <Tooltip content={<CsatItbdTooltip />} />
              <Legend />
              <Bar dataKey="positive" name="Positive" stackId="ratings" fill={RATING_COLORS.positive} radius={[4, 4, 0, 0]} />
              <Bar dataKey="neutral" name="Neutral" stackId="ratings" fill={RATING_COLORS.neutral} />
              <Bar dataKey="negative" name="Negative" stackId="ratings" fill={RATING_COLORS.negative} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </section>
  );
}
