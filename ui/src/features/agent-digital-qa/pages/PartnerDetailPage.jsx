import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';
import QAHeader from './QAHeader';

const qaClient = createAgentClient('agent-digital-qa');
const LIMIT = 10;

function GradeTag({ grade }) {
  const styles = {
    'Excellent':         'bg-green-500/20 text-green-400 border border-green-500/30',
    'Good':              'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    'Needs Improvement': 'bg-amber-500/20 text-amber-400 border border-amber-500/30',
    'Poor':              'bg-red-500/20 text-red-400 border border-red-500/30',
  };
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-semibold ${styles[grade] || 'bg-white/10 text-text-secondary'}`}>
      {grade}
    </span>
  );
}

const GRADE_FILTERS = [
  { label: 'Excellent',         key: 'excellent',         color: 'text-green-400', activeRing: 'ring-green-500',  check: s => s >= 90 },
  { label: 'Good',              key: 'good',              color: 'text-blue-400',  activeRing: 'ring-blue-500',   check: s => s >= 70 && s < 90 },
  { label: 'Needs Improvement', key: 'needs_improvement', color: 'text-amber-400', activeRing: 'ring-amber-500',  check: s => s >= 50 && s < 70 },
  { label: 'Poor',              key: 'poor',              color: 'text-red-400',   activeRing: 'ring-red-500',    check: s => s < 50 },
];

export default function PartnerDetailPage() {
  const { clientName } = useParams();
  const navigate       = useNavigate();

  const [summary,     setSummary]     = useState(null);
  const [audits,      setAudits]      = useState([]);
  const [total,       setTotal]       = useState(0);
  const [page,        setPage]        = useState(1);
  const [loading,     setLoading]     = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [activeFilter, setActiveFilter] = useState(null);

  const decodedName = decodeURIComponent(clientName);

  const fetchPage = (pageNum, replace = false) => {
    const setter = pageNum === 1 ? setLoading : setLoadingMore;
    setter(true);
    qaClient.get('/dashboard/audits', { params: { client: decodedName, page: pageNum, limit: LIMIT } })
      .then(res => {
        const { data, total: t } = res.data;
        setAudits(prev => replace ? data : [...prev, ...data]);
        setTotal(t);
        setPage(pageNum);
      })
      .catch(err => console.error('Failed to load partner audits:', err))
      .finally(() => setter(false));
  };

  // Load partner summary stats (from Redis-cached partners endpoint)
  useEffect(() => {
    qaClient.get('/dashboard/partners')
      .then(res => {
        const match = res.data.partners?.find(p => p.client_name === decodedName);
        if (match) setSummary(match);
      })
      .catch(() => {});
    fetchPage(1, true);
  }, [decodedName]);

  const dist = summary?.score_distribution ?? { excellent: 0, good: 0, needs_improvement: 0, poor: 0 };

  const filtered = activeFilter
    ? audits.filter(a => GRADE_FILTERS.find(f => f.key === activeFilter)?.check(a.percentage ?? 0))
    : audits;

  return (
    <div className="p-8 pb-20 max-w-6xl mx-auto">
      <QAHeader activeMode="ticket-qa" />

      <div className="flex items-center gap-2 text-sm text-text-secondary mb-3">
        <button onClick={() => navigate('/agents/agent-digital-qa/ticket-qa')} className="hover:text-text-primary transition-colors">
          Ticket QA
        </button>
        <span>/</span>
        <button onClick={() => navigate('/agents/agent-digital-qa/partners')} className="hover:text-text-primary transition-colors">
          Partners
        </button>
        <span>/</span>
        <span className="text-text-primary">{decodedName}</span>
      </div>

      <div className="mb-6">
        <h1 className="text-3xl font-black text-text-primary">{decodedName}</h1>
        {!loading && (
          <p className="text-text-secondary mt-1">
            {total} audit{total !== 1 ? 's' : ''}
            {summary ? ` · Avg score: ` : ''}
            {summary && <span className="text-text-primary font-semibold">{summary.average_percentage}%</span>}
          </p>
        )}
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-8">
            {GRADE_FILTERS.map(({ label, key, color, activeRing }) => (
              <div
                key={key}
                className={`glass-panel p-4 text-center cursor-pointer hover:bg-white/5 transition-colors ring-inset ${activeFilter === key ? `ring-2 ${activeRing}` : 'ring-0'}`}
                onClick={() => setActiveFilter(activeFilter === key ? null : key)}
              >
                <p className={`text-2xl font-black ${color}`}>{dist[key] ?? 0}</p>
                <p className="text-text-secondary text-xs mt-1">{label}</p>
              </div>
            ))}
          </div>

          <div className="glass-panel p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-text-primary">
                {activeFilter ? GRADE_FILTERS.find(f => f.key === activeFilter)?.label : 'All Audits'}
              </h2>
              {activeFilter && (
                <button
                  onClick={() => setActiveFilter(null)}
                  className="text-xs text-text-secondary hover:text-text-primary transition-colors flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/15"
                >
                  <span>✕</span> Remove filter
                </button>
              )}
            </div>

            {filtered.length === 0 ? (
              <p className="text-text-secondary text-sm">No audits found.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-text-secondary border-b border-white/10">
                      <th className="text-left pb-3 font-medium">Ticket</th>
                      <th className="text-left pb-3 font-medium hidden sm:table-cell">Technician</th>
                      <th className="text-left pb-3 font-medium hidden md:table-cell">Team</th>
                      <th className="text-left pb-3 font-medium">Score</th>
                      <th className="text-left pb-3 font-medium">Grade</th>
                      <th className="text-left pb-3 font-medium hidden sm:table-cell">Date</th>
                      <th className="pb-3"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map(audit => (
                      <tr
                        key={audit.audit_id}
                        className="border-b border-white/5 hover:bg-white/5 transition-colors cursor-pointer"
                        onClick={() => navigate(`/agents/agent-digital-qa/audits/${audit.audit_id}`)}
                      >
                        <td className="py-3 text-text-primary font-medium">
                          <div className="max-w-xs truncate">{audit.ticket_title}</div>
                          <div className="text-xs text-text-secondary">#{audit.ticket_id}</div>
                        </td>
                        <td className="py-3 text-text-secondary hidden sm:table-cell">{audit.technician || '—'}</td>
                        <td className="py-3 text-text-secondary hidden md:table-cell text-xs">{audit.team || '—'}</td>
                        <td className="py-3 text-text-primary font-bold">{audit.percentage}%</td>
                        <td className="py-3"><GradeTag grade={audit.grade} /></td>
                        <td className="py-3 text-text-secondary hidden sm:table-cell">
                          {new Date(audit.audited_at).toLocaleDateString()}
                        </td>
                        <td className="py-3 text-brand text-xs">View →</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {!activeFilter && audits.length < total && (
              <div className="mt-4">
                <button
                  onClick={() => fetchPage(page + 1)}
                  disabled={loadingMore}
                  className="text-xs text-brand hover:opacity-80 transition-opacity disabled:opacity-50"
                >
                  {loadingMore ? 'Loading…' : `Load more (${total - audits.length} remaining)`}
                </button>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
