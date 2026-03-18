import { useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
} from 'recharts';
import {
  buildAgentReport,
  dailyManualTotals,
  emailManualTotals,
  fetchPartnerData,
  formatDateRange,
  normalizeDateFilters,
  partnerFromSlug,
  rowTotal,
  sumManualKpis,
  totalManualValue,
} from '../lib/teamGpsData';

const CHART_COLORS = [
  'var(--color-brand-main)',
  '#10b981',
  '#f59e0b',
  '#3b82f6',
  '#8b5cf6',
];

export default function QBRPartnerInsightsPage() {
  const { partnerSlug } = useParams();
  const [searchParams] = useSearchParams();
  const { startDate, endDate } = normalizeDateFilters({
    startDate: searchParams.get('start_date'),
    endDate: searchParams.get('end_date'),
  });

  const partner = partnerFromSlug(partnerSlug);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [records, setRecords] = useState([]);

  useEffect(() => {
    if (!partner) {
      setLoading(false);
      return;
    }

    let active = true;

    const load = async () => {
      setLoading(true);
      setError('');

      const response = await fetchPartnerData(partner, {
        startDate,
        endDate,
      });

      if (!active) return;

      setRecords(response.records || []);
      if (response.error) {
        setError(response.error);
      }

      setLoading(false);
    };

    void load();

    return () => {
      active = false;
    };
  }, [partner, startDate, endDate]);

  const dateRange = useMemo(() => formatDateRange(records), [records]);
  const totalValue = useMemo(() => totalManualValue(records), [records]);
  const uniqueEmails = useMemo(() => new Set(records.map((row) => row.email)).size, [records]);
  const kpiTotals = useMemo(() => sumManualKpis(records), [records]);
  const dailyTrend = useMemo(() => dailyManualTotals(records), [records]);
  const emailTotals = useMemo(() => emailManualTotals(records).slice(0, 8), [records]);
  const agentRows = useMemo(() => buildAgentReport(records, partner || ''), [records, partner]);
  const recentRows = useMemo(
    () => [...records].sort((a, b) => String(b.date).localeCompare(String(a.date))).slice(0, 12),
    [records]
  );

  if (!partner) {
    return (
      <div className="p-8 pb-20 max-w-7xl mx-auto">
        <div className="glass-panel p-8 text-center">
          <h1 className="text-2xl font-semibold text-text-primary">Partner Not Found</h1>
          <p className="text-text-secondary mt-2">The requested partner does not exist.</p>
          <Link to="/agents/agent-digital-qbr" className="btn btn-glass mt-6">Back to Main Dashboard</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-text-muted">Partner Detail</p>
          <h1 className="text-3xl md:text-4xl font-semibold tracking-tight text-text-primary">{partner}</h1>
          <p className="mt-1 text-sm text-text-secondary">Deep dive into KPI trends and contributions.</p>
        </div>
        <Link
          to={`/agents/agent-digital-qbr?start_date=${startDate}&end_date=${endDate}`}
          className="btn btn-glass px-4 py-2"
        >
          Back to Main Dashboard
        </Link>
      </header>

      {loading ? (
        <div className="glass-panel p-10 text-center text-text-secondary">
          <div className="inline-flex items-center gap-3">
            <Loader2 size={18} className="animate-spin text-brand" />
            <span>Loading partner data from TeamGPS...</span>
          </div>
        </div>
      ) : error ? (
        <div className="glass-panel p-4 border border-red-500/40 bg-red-500/10 text-red-300 text-sm">{error}</div>
      ) : (
        <>
          <section className="mb-6 grid gap-4 md:grid-cols-4">
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Records</p>
              <p className="mt-2 text-xl font-semibold text-text-primary">{records.length}</p>
            </article>
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Unique Emails</p>
              <p className="mt-2 text-xl font-semibold text-text-primary">{uniqueEmails}</p>
            </article>
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Date Range</p>
              <p className="mt-2 text-sm font-semibold text-text-primary">{dateRange}</p>
            </article>
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Total KPI Value</p>
              <p className="mt-2 text-xl font-semibold text-text-primary">{totalValue.toFixed(1)}</p>
            </article>
          </section>

          <section className="mb-6 grid gap-6 lg:grid-cols-[1.3fr_1fr]">
            <div className="glass-panel p-5">
              <h3 className="text-lg font-semibold text-text-primary">Daily Trend</h3>
              <p className="text-xs text-text-muted">Manual KPI total by date</p>
              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={dailyTrend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--color-glass-border-val)" />
                    <XAxis dataKey="label" tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <YAxis tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-secondary)',
                        border: '1px solid var(--color-glass-border-val)',
                        color: 'var(--color-text-main)',
                      }}
                    />
                    <Line type="monotone" dataKey="value" stroke="var(--color-brand-main)" strokeWidth={2.5} dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="glass-panel p-5">
              <h3 className="text-lg font-semibold text-text-primary">KPI Distribution</h3>
              <p className="text-xs text-text-muted">Share by KPI type</p>
              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={kpiTotals} dataKey="value" nameKey="label" innerRadius={60} outerRadius={95}>
                      {kpiTotals.map((item, index) => (
                        <Cell key={item.label} fill={CHART_COLORS[index % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-secondary)',
                        border: '1px solid var(--color-glass-border-val)',
                        color: 'var(--color-text-main)',
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </section>

          <section className="mb-6 grid gap-6 lg:grid-cols-2">
            <div className="glass-panel p-5">
              <h3 className="text-lg font-semibold text-text-primary">KPI Totals</h3>
              <p className="text-xs text-text-muted">Manual KPI totals</p>
              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={kpiTotals.slice(0, 10)} layout="vertical" margin={{ top: 4, right: 16, left: 12, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--color-glass-border-val)" />
                    <XAxis type="number" tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <YAxis dataKey="label" type="category" width={130} tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-secondary)',
                        border: '1px solid var(--color-glass-border-val)',
                        color: 'var(--color-text-main)',
                      }}
                    />
                    <Bar dataKey="value" fill="var(--color-brand-main)" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="glass-panel p-5">
              <h3 className="text-lg font-semibold text-text-primary">Top Contributors</h3>
              <p className="text-xs text-text-muted">Total KPI value by email</p>
              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={emailTotals} layout="vertical" margin={{ top: 4, right: 16, left: 12, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--color-glass-border-val)" />
                    <XAxis type="number" tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <YAxis dataKey="label" type="category" width={130} tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-secondary)',
                        border: '1px solid var(--color-glass-border-val)',
                        color: 'var(--color-text-main)',
                      }}
                    />
                    <Bar dataKey="value" fill="#10b981" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </section>

          <section className="glass-panel p-5 mb-6 overflow-x-auto">
            <h3 className="text-lg font-semibold text-text-primary">Utilization Report</h3>
            <p className="text-xs text-text-muted mb-4">Grouped by partner and identifier</p>
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                  <th className="px-3 py-2">Agent</th>
                  <th className="px-3 py-2">Email</th>
                  <th className="px-3 py-2">Billable Hours</th>
                  <th className="px-3 py-2">Non-Billable Hours</th>
                </tr>
              </thead>
              <tbody>
                {agentRows.map((agent) => (
                  <tr key={`util-${agent.partner}-${agent.identifier ?? agent.email}`} className="border-b border-glass-border/60">
                    <td className="px-3 py-2 font-medium text-text-primary">{agent.agentName}</td>
                    <td className="px-3 py-2 text-text-secondary">{agent.email}</td>
                    <td className="px-3 py-2 text-text-secondary">{agent.billableHours.toFixed(1)}</td>
                    <td className="px-3 py-2 text-text-secondary">{agent.nonBillableHours.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="glass-panel p-5 mb-6 overflow-x-auto">
            <h3 className="text-lg font-semibold text-text-primary">Ticket Report</h3>
            <p className="text-xs text-text-muted mb-4">Grouped by partner and identifier</p>
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                  <th className="px-3 py-2">Agent</th>
                  <th className="px-3 py-2">Email</th>
                  <th className="px-3 py-2">Tickets Closed</th>
                  <th className="px-3 py-2">Tickets Worked</th>
                </tr>
              </thead>
              <tbody>
                {agentRows.map((agent) => (
                  <tr key={`ticket-${agent.partner}-${agent.identifier ?? agent.email}`} className="border-b border-glass-border/60">
                    <td className="px-3 py-2 font-medium text-text-primary">{agent.agentName}</td>
                    <td className="px-3 py-2 text-text-secondary">{agent.email}</td>
                    <td className="px-3 py-2 text-text-secondary">{agent.ticketsClosed.toFixed(1)}</td>
                    <td className="px-3 py-2 text-text-secondary">{agent.ticketsWorked.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="glass-panel p-5 overflow-x-auto">
            <h3 className="text-lg font-semibold text-text-primary">Recent Records</h3>
            <p className="text-xs text-text-muted mb-4">Latest rows for quick inspection</p>
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                  <th className="px-3 py-2">Date</th>
                  <th className="px-3 py-2">Email</th>
                  <th className="px-3 py-2">Row KPI Total</th>
                </tr>
              </thead>
              <tbody>
                {recentRows.map((row) => (
                  <tr key={`${row.date}-${row.email}-${row.partner}`} className="border-b border-glass-border/60">
                    <td className="px-3 py-2 text-text-secondary">{row.date}</td>
                    <td className="px-3 py-2 text-text-secondary">{row.email}</td>
                    <td className="px-3 py-2 font-medium text-text-primary">{rowTotal(row).toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  );
}
