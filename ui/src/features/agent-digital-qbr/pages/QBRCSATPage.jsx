import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
} from 'recharts';
import {
  buildCsatCompanyReport,
  buildCsatSummary,
  buildCsatTeamMemberReport,
  csatDailyReviewTotals,
  csatRatingDistribution,
  fetchCsatReviews,
  normalizeDateFilters,
} from '../lib/teamGpsData';

const CHART_COLORS = [
  'var(--color-brand-main)',
  '#10b981',
  '#f59e0b',
  '#ef4444',
  '#3b82f6',
];

function formatSubmittedDate(isoDateTime) {
  const parsed = new Date(isoDateTime);
  if (Number.isNaN(parsed.getTime())) return isoDateTime;
  return parsed.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function ratingPillClass(rating) {
  const normalized = String(rating || '').toLowerCase();
  if (normalized === 'positive') return 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30';
  if (normalized === 'negative') return 'bg-red-500/15 text-red-400 border border-red-500/30';
  if (normalized === 'neutral') return 'bg-amber-500/15 text-amber-400 border border-amber-500/30';
  return 'bg-background-tertiary text-text-muted border border-glass-border';
}

function firstTeamMember(review) {
  return Array.isArray(review?.team_members) && review.team_members.length ? review.team_members[0] : null;
}

export default function QBRCSATPage() {
  const [searchParams] = useSearchParams();
  const { startDate, endDate } = normalizeDateFilters({
    startDate: searchParams.get('start_date'),
    endDate: searchParams.get('end_date'),
  });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reviews, setReviews] = useState([]);

  useEffect(() => {
    let active = true;

    const load = async () => {
      setLoading(true);
      setError('');

      const response = await fetchCsatReviews({
        startDate,
        endDate,
        fetchAll: true,
      });

      if (!active) return;

      if (response.error) {
        setError(response.error);
      }

      setReviews(response.reviews || []);
      setLoading(false);
    };

    void load();

    return () => {
      active = false;
    };
  }, [startDate, endDate]);

  const summary = useMemo(() => buildCsatSummary(reviews), [reviews]);
  const ratingMix = useMemo(() => csatRatingDistribution(reviews), [reviews]);
  const dailyTotals = useMemo(() => csatDailyReviewTotals(reviews), [reviews]);
  const companyRows = useMemo(() => buildCsatCompanyReport(reviews), [reviews]);
  const teamRows = useMemo(() => buildCsatTeamMemberReport(reviews), [reviews]);

  const companyVolumeChart = useMemo(
    () => companyRows.slice(0, 12).map((row) => ({ label: row.company, value: row.totalReviews })),
    [companyRows]
  );
  const companyScoreChart = useMemo(
    () => companyRows.slice(0, 12).map((row) => ({ label: row.company, value: Number(row.csatScore.toFixed(1)) })),
    [companyRows]
  );
  const recentReviews = useMemo(
    () => [...reviews].sort((a, b) => String(b.submitted_date).localeCompare(String(a.submitted_date))).slice(0, 20),
    [reviews]
  );

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-text-muted">CSAT Insights</p>
          <h1 className="text-3xl md:text-4xl font-semibold tracking-tight text-text-primary">Customer Satisfaction Detail</h1>
          <p className="mt-1 text-sm text-text-secondary">Date window: {startDate} to {endDate}</p>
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
            <span>Loading CSAT data from TeamGPS...</span>
          </div>
        </div>
      ) : error ? (
        <div className="glass-panel p-4 border border-red-500/40 bg-red-500/10 text-red-300 text-sm">{error}</div>
      ) : (
        <>
          <section className="mb-6 grid gap-4 md:grid-cols-5">
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">CSAT Score</p>
              <p className="mt-2 text-xl font-semibold text-text-primary">{summary.csatScore.toFixed(1)}%</p>
            </article>
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Total Reviews</p>
              <p className="mt-2 text-xl font-semibold text-text-primary">{summary.totalReviews}</p>
            </article>
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Positive</p>
              <p className="mt-2 text-xl font-semibold text-emerald-400">{summary.positiveCount}</p>
            </article>
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Neutral</p>
              <p className="mt-2 text-xl font-semibold text-amber-400">{summary.neutralCount}</p>
            </article>
            <article className="glass-panel p-4">
              <p className="text-xs uppercase tracking-wide text-text-muted">Negative</p>
              <p className="mt-2 text-xl font-semibold text-red-400">{summary.negativeCount}</p>
            </article>
          </section>

          <section className="mb-6 grid gap-6 lg:grid-cols-2">
            <div className="glass-panel p-5">
              <h3 className="text-lg font-semibold text-text-primary">Rating Distribution</h3>
              <p className="text-xs text-text-muted">Based on review ratings</p>
              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={ratingMix} dataKey="value" nameKey="label" innerRadius={60} outerRadius={95}>
                      {ratingMix.map((item, index) => (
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

            <div className="glass-panel p-5">
              <h3 className="text-lg font-semibold text-text-primary">Daily Review Trend</h3>
              <p className="text-xs text-text-muted">CSAT reviews submitted per day</p>
              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={dailyTotals}>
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
          </section>

          <section className="mb-6 grid gap-6 lg:grid-cols-2">
            <div className="glass-panel p-5">
              <h3 className="text-lg font-semibold text-text-primary">Top Companies by Review Volume</h3>
              <p className="text-xs text-text-muted">How many CSAT entries each company has</p>
              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={companyVolumeChart} layout="vertical" margin={{ top: 4, right: 16, left: 12, bottom: 4 }}>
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
              <h3 className="text-lg font-semibold text-text-primary">Top Companies by CSAT Score</h3>
              <p className="text-xs text-text-muted">Positive rating % by company</p>
              <div className="h-64 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={companyScoreChart} layout="vertical" margin={{ top: 4, right: 16, left: 12, bottom: 4 }}>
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
            <h3 className="text-lg font-semibold text-text-primary">Company-Wise CSAT Breakdown</h3>
            <p className="text-xs text-text-muted mb-4">Bifurcated by company name using rating-level counts</p>
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                  <th className="px-3 py-2">Company</th>
                  <th className="px-3 py-2">Reviews</th>
                  <th className="px-3 py-2">Positive</th>
                  <th className="px-3 py-2">Neutral</th>
                  <th className="px-3 py-2">Negative</th>
                  <th className="px-3 py-2">CSAT Score</th>
                </tr>
              </thead>
              <tbody>
                {companyRows.map((row) => (
                  <tr key={row.company} className="border-b border-glass-border/60">
                    <td className="px-3 py-2 font-medium text-text-primary">{row.company}</td>
                    <td className="px-3 py-2 text-text-secondary">{row.totalReviews}</td>
                    <td className="px-3 py-2 text-emerald-400">{row.positiveCount}</td>
                    <td className="px-3 py-2 text-amber-400">{row.neutralCount}</td>
                    <td className="px-3 py-2 text-red-400">{row.negativeCount}</td>
                    <td className="px-3 py-2 font-semibold text-text-primary">{row.csatScore.toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="glass-panel p-5 mb-6 overflow-x-auto">
            <h3 className="text-lg font-semibold text-text-primary">Team Breakdown</h3>
            <p className="text-xs text-text-muted mb-4">Team member and manager</p>
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                  <th className="px-3 py-2">Team Member</th>
                  <th className="px-3 py-2">Member Email</th>
                  <th className="px-3 py-2">Manager</th>
                  <th className="px-3 py-2">Manager Email</th>
                  <th className="px-3 py-2">Companies</th>
                  <th className="px-3 py-2">Reviews</th>
                  <th className="px-3 py-2">CSAT Score</th>
                </tr>
              </thead>
              <tbody>
                {teamRows.map((row) => (
                  <tr key={`${row.memberName}-${row.memberEmail}-${row.managerName}`} className="border-b border-glass-border/60">
                    <td className="px-3 py-2 font-medium text-text-primary">{row.memberName}</td>
                    <td className="px-3 py-2 text-text-secondary">{row.memberEmail}</td>
                    <td className="px-3 py-2 text-text-secondary">{row.managerName}</td>
                    <td className="px-3 py-2 text-text-secondary">{row.managerEmail}</td>
                    <td className="px-3 py-2 text-text-secondary">{row.companies.join(', ')}</td>
                    <td className="px-3 py-2 text-text-secondary">{row.totalReviews}</td>
                    <td className="px-3 py-2 font-semibold text-text-primary">{row.csatScore.toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="glass-panel p-5 overflow-x-auto">
            <h3 className="text-lg font-semibold text-text-primary">Recent CSAT Reviews</h3>
            <p className="text-xs text-text-muted mb-4">Latest feedback entries</p>
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                  <th className="px-3 py-2">Submitted</th>
                  <th className="px-3 py-2">Company</th>
                  <th className="px-3 py-2">Rating</th>
                  <th className="px-3 py-2">Team Member</th>
                  <th className="px-3 py-2">Manager</th>
                  <th className="px-3 py-2">Comment</th>
                </tr>
              </thead>
              <tbody>
                {recentReviews.map((review) => {
                  const owner = firstTeamMember(review);
                  return (
                    <tr key={review.id} className="border-b border-glass-border/60">
                      <td className="px-3 py-2 text-text-secondary">{formatSubmittedDate(review.submitted_date)}</td>
                      <td className="px-3 py-2 font-medium text-text-primary">{review.company || 'Unknown Company'}</td>
                      <td className="px-3 py-2">
                        <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${ratingPillClass(review.rating)}`}>
                          {review.rating || 'Unknown'}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-text-secondary">{owner?.full_name || owner?.identifier || 'Unassigned'}</td>
                      <td className="px-3 py-2 text-text-secondary">{owner?.manager?.name || 'Unknown Manager'}</td>
                      <td className="px-3 py-2 text-text-secondary">{review.comment?.trim() || 'No comment'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  );
}
