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
  fetchCsatReviews,
  fetchPartnerData,
  formatDateRange,
  normalizeDateFilters,
  partnerFromSlug,
  rowTotal,
  sumManualKpis,
} from '../lib/teamGpsData';
import CsatItbdSlide from '../components/CsatItbdSlide';
import CsatReviewsTable from '../components/CsatReviewsTable';

const CHART_COLORS = [
  'var(--color-brand-main)',
  '#10b981',
  '#f59e0b',
  '#3b82f6',
  '#8b5cf6',
];
const WINDOW_OPTIONS = ['7', '15', '30', '60', '90', 'custom'];

function toIsoDate(input) {
  const parsed = new Date(input);
  const year = parsed.getFullYear();
  const month = String(parsed.getMonth() + 1).padStart(2, '0');
  const day = String(parsed.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function getTrailingWindowRange(days = 30) {
  const end = new Date();
  end.setHours(0, 0, 0, 0);
  const start = new Date(end);
  start.setDate(end.getDate() - (days - 1));
  return {
    startDate: toIsoDate(start),
    endDate: toIsoDate(end),
  };
}

function getWindowRange(windowKey, customStartDate, customEndDate) {
  if (windowKey === 'custom') {
    return {
      startDate: customStartDate,
      endDate: customEndDate,
    };
  }

  const days = Number(windowKey);
  if (!Number.isFinite(days) || days <= 0) {
    return getTrailingWindowRange(30);
  }

  return getTrailingWindowRange(days);
}

function getWindowKeyForRange(startDate, endDate) {
  for (const option of WINDOW_OPTIONS) {
    if (option === 'custom') continue;
    const range = getTrailingWindowRange(Number(option));
    if (range.startDate === startDate && range.endDate === endDate) {
      return option;
    }
  }

  return 'custom';
}

export default function QBRPartnerInsightsPage() {
  const { partnerSlug } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const searchStartDate = searchParams.get('start_date');
  const searchEndDate = searchParams.get('end_date');
  const urlRange = useMemo(() => {
    if (searchStartDate || searchEndDate) {
      return normalizeDateFilters({
        startDate: searchStartDate,
        endDate: searchEndDate,
      });
    }

    return getTrailingWindowRange(30);
  }, [searchStartDate, searchEndDate]);

  const partner = partnerFromSlug(partnerSlug);
  const [windowKey, setWindowKey] = useState(() => getWindowKeyForRange(urlRange.startDate, urlRange.endDate));
  const [customStartDate, setCustomStartDate] = useState(urlRange.startDate);
  const [customEndDate, setCustomEndDate] = useState(urlRange.endDate);
  const [requestState, setRequestState] = useState(() => ({
    startDate: urlRange.startDate,
    endDate: urlRange.endDate,
    requestId: 0,
    forceRefresh: false,
  }));

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [records, setRecords] = useState([]);
  const [csatLoading, setCsatLoading] = useState(true);
  const [csatError, setCsatError] = useState('');
  const [csatReviews, setCsatReviews] = useState([]);
  const isCustomRangeValid = Boolean(customStartDate && customEndDate) && customStartDate <= customEndDate;
  const appliedWindowLabel = `${requestState.startDate} to ${requestState.endDate}`;

  useEffect(() => {
    const nextWindowKey = getWindowKeyForRange(urlRange.startDate, urlRange.endDate);

    setWindowKey((current) => (current === nextWindowKey ? current : nextWindowKey));
    setCustomStartDate((current) => (current === urlRange.startDate ? current : urlRange.startDate));
    setCustomEndDate((current) => (current === urlRange.endDate ? current : urlRange.endDate));
    setRequestState((current) => {
      if (current.startDate === urlRange.startDate && current.endDate === urlRange.endDate) {
        return current;
      }

      return {
        startDate: urlRange.startDate,
        endDate: urlRange.endDate,
        requestId: current.requestId + 1,
        forceRefresh: false,
      };
    });
  }, [urlRange.endDate, urlRange.startDate]);

  useEffect(() => {
    if (!partner) {
      setLoading(false);
      setCsatLoading(false);
      setRecords([]);
      setCsatReviews([]);
      return;
    }

    let active = true;

    const loadDashboard = async () => {
      setLoading(true);
      setError('');
      setCsatLoading(true);
      setCsatError('');

      const [partnerResponse, csatResponse] = await Promise.all([
        fetchPartnerData(partner, {
          startDate: requestState.startDate,
          endDate: requestState.endDate,
          forceRefresh: requestState.forceRefresh,
        }),
        fetchCsatReviews({
          startDate: requestState.startDate,
          endDate: requestState.endDate,
          fetchAll: true,
          forceRefresh: requestState.forceRefresh,
        }),
      ]);

      if (!active) return;

      setRecords(partnerResponse.records || []);
      setError(partnerResponse.error || '');

      if (csatResponse.error) {
        setCsatError(csatResponse.error);
        setCsatReviews([]);
      } else {
        setCsatError('');
        setCsatReviews(csatResponse.reviews || []);
      }

      setLoading(false);
      setCsatLoading(false);
    };

    void loadDashboard();

    return () => {
      active = false;
    };
  }, [partner, requestState.endDate, requestState.forceRefresh, requestState.requestId, requestState.startDate]);

  const dateRange = useMemo(() => formatDateRange(records), [records]);
  const uniqueEmails = useMemo(() => new Set(records.map((row) => row.email)).size, [records]);
  const kpiTotals = useMemo(() => sumManualKpis(records), [records]);
  const dailyTrend = useMemo(() => dailyManualTotals(records), [records]);
  const emailTotals = useMemo(() => emailManualTotals(records).slice(0, 8), [records]);
  const agentRows = useMemo(() => buildAgentReport(records, partner || ''), [records, partner]);
  const recentRows = useMemo(
    () => [...records].sort((a, b) => String(b.date).localeCompare(String(a.date))).slice(0, 12),
    [records]
  );
  const sortedCsatReviews = useMemo(
    () => [...csatReviews].sort((a, b) => String(b.submitted_date).localeCompare(String(a.submitted_date))),
    [csatReviews]
  );
  const handleRefreshDashboard = () => {
    if (windowKey === 'custom' && !isCustomRangeValid) return;

    const nextRange = getWindowRange(windowKey, customStartDate, customEndDate);

    setRequestState((current) => ({
      startDate: nextRange.startDate,
      endDate: nextRange.endDate,
      requestId: current.requestId + 1,
      forceRefresh: true,
    }));
    setSearchParams({
      start_date: nextRange.startDate,
      end_date: nextRange.endDate,
    });
  };

  if (!partner) {
    return (
      <div className="p-8 pb-20 max-w-7xl mx-auto">
        <div className="glass-panel p-8 text-center">
          <h1 className="text-2xl font-semibold text-text-primary">Partner Not Found</h1>
          <p className="text-text-secondary mt-2">The requested partner does not exist.</p>
          <Link to="/agents/agent-digital-qbr" className="btn btn-glass mt-6">Back to MDE Workspace</Link>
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
        <div className="flex flex-wrap items-center gap-3">
          <Link
            to={`/agents/agent-digital-qbr/mde/generate-qbr?client=${encodeURIComponent(partner)}`}
            className="btn btn-primary px-4 py-2"
          >
            Open QBR Generator
          </Link>
          <Link
            to={`/agents/agent-digital-qbr?start_date=${requestState.startDate}&end_date=${requestState.endDate}`}
            className="btn btn-glass px-4 py-2"
          >
            Back to MDE Workspace
          </Link>
        </div>
      </header>

      <section className="glass-panel p-5 mb-6">
        <div className="flex flex-wrap items-center gap-2">
          {WINDOW_OPTIONS.map((option) => {
            const active = windowKey === option;
            const label = option === 'custom' ? 'Custom' : `Last ${option} Days`;
            return (
              <button
                key={option}
                type="button"
                className={`btn px-4 py-2 ${active ? 'btn-primary' : 'btn-glass'}`}
                onClick={() => setWindowKey(option)}
              >
                {label}
              </button>
            );
          })}
        </div>

        {windowKey === 'custom' && (
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="mde-custom-start" className="text-xs uppercase tracking-wide text-text-muted">
                Custom Start Date
              </label>
              <input
                id="mde-custom-start"
                type="date"
                value={customStartDate}
                onChange={(event) => setCustomStartDate(event.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="mde-custom-end" className="text-xs uppercase tracking-wide text-text-muted">
                Custom End Date
              </label>
              <input
                id="mde-custom-end"
                type="date"
                value={customEndDate}
                onChange={(event) => setCustomEndDate(event.target.value)}
              />
            </div>
          </div>
        )}

        {windowKey === 'custom' && !isCustomRangeValid && (
          <p className="mt-3 text-sm text-red-400">Custom end date must be on or after custom start date.</p>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-4">
          <button
            type="button"
            className="btn btn-primary px-5 py-2"
            disabled={loading || csatLoading || (windowKey === 'custom' && !isCustomRangeValid)}
            onClick={handleRefreshDashboard}
          >
            {loading || csatLoading ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Loading...
              </>
            ) : (
              'Refresh Dashboard'
            )}
          </button>
          <p className="text-xs text-text-muted">Applied range: {appliedWindowLabel}</p>
        </div>
      </section>

      {loading ? (
        <div className="glass-panel p-10 text-center text-text-secondary">
          <div className="inline-flex items-center gap-3">
            <Loader2 size={18} className="animate-spin text-brand" />
            <span>Loading partner data from TeamGPS...</span>
          </div>
          <p className="mt-3 text-xs text-text-muted">Current window: {appliedWindowLabel}</p>
        </div>
      ) : error ? (
        <div className="glass-panel p-4 border border-red-500/40 bg-red-500/10 text-red-300 text-sm">{error}</div>
      ) : (
        <>
          <section className="mb-6 grid gap-4 md:grid-cols-2">
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Engineers</p>
              <p className="mt-2 text-xl font-semibold text-text-primary">{uniqueEmails}</p>
            </article>
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Date Range</p>
              <p className="mt-2 text-sm font-semibold text-text-primary">{dateRange}</p>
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

          <section className="mb-6">
            <div className="mb-4">
              <h3 className="text-lg font-semibold text-text-primary">CSAT - ITBD</h3>
              <p className="text-xs text-text-muted">Currently showing all Team GPS CSAT data for the selected date range.</p>
            </div>
            <CsatItbdSlide
              reviews={csatReviews}
              loading={csatLoading}
              error={csatError}
              subtitle="Engineer-level CSAT distribution from Team GPS survey ratings."
            />
          </section>

          <section className="mb-6">
            <CsatReviewsTable
              reviews={sortedCsatReviews}
              title="CSAT Comments"
              subtitle="TeamGPS comments and review metadata for the applied MDE date range."
              emptyMessage="No CSAT reviews are available for the applied date range."
            />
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
