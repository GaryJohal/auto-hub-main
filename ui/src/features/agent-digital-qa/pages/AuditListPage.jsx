import { useEffect, useState, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');
const LIMIT = 10;

function GradeTag({ grade }) {
  const styles = {
    'Excellent':          'bg-green-500/20 text-green-400 border border-green-500/30',
    'Good':               'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    'Needs Improvement':  'bg-amber-500/20 text-amber-400 border border-amber-500/30',
    'Poor':               'bg-red-500/20 text-red-400 border border-red-500/30',
  };
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-semibold ${styles[grade] || 'bg-white/10 text-text-secondary'}`}>
      {grade}
    </span>
  );
}

const SCORE_FILTERS = {
  good:    { label: 'Good (≥70%)',              test: a => a.percentage >= 70 },
  below70: { label: 'Needs Improvement (<70%)', test: a => a.percentage < 70  },
};

export default function AuditListPage() {
  const navigate        = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [audits,   setAudits]   = useState([]);
  const [total,    setTotal]    = useState(0);
  const [page,     setPage]     = useState(1);
  const [loading,  setLoading]  = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [search,   setSearch]   = useState('');

  const scoreFilter = searchParams.get('score');

  const fetchPage = useCallback((pageNum, replace = false) => {
    const setter = pageNum === 1 ? setLoading : setLoadingMore;
    setter(true);
    qaClient.get('/audits', { params: { page: pageNum, limit: LIMIT } })
      .then(res => {
        const { data, total: t } = res.data;
        setAudits(prev => replace ? data : [...prev, ...data]);
        setTotal(t);
        setPage(pageNum);
      })
      .catch(err => console.error('Failed to load audits:', err))
      .finally(() => setter(false));
  }, []);

  useEffect(() => { fetchPage(1, true); }, [fetchPage]);

  const filtered = audits
    .filter(a => !scoreFilter || SCORE_FILTERS[scoreFilter]?.test(a))
    .filter(a =>
      !search ||
      a.ticket_id?.toLowerCase().includes(search.toLowerCase()) ||
      a.ticket_title?.toLowerCase().includes(search.toLowerCase()) ||
      a.technician?.toLowerCase().includes(search.toLowerCase())
    );

  const hasMore = audits.length < total;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
      </div>
    );
  }

  return (
    <div className="p-8 pb-20 max-w-6xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
        <div>
          <button
            onClick={() => navigate(-1)}
            className="text-text-secondary hover:text-text-primary transition-colors text-sm mb-2 block"
          >
            ← Back
          </button>
          <h1 className="text-3xl font-black text-text-primary">All Audits</h1>
          <p className="text-text-secondary mt-1">
            {scoreFilter ? `${filtered.length} of ` : ''}{total} audit{total !== 1 ? 's' : ''}
            {scoreFilter && SCORE_FILTERS[scoreFilter] && (
              <span className={`ml-2 inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-semibold ${
                scoreFilter === 'good'
                  ? 'bg-green-500/20 text-green-400 border border-green-500/30'
                  : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
              }`}>
                {SCORE_FILTERS[scoreFilter].label}
                <button
                  onClick={() => setSearchParams({})}
                  className="opacity-60 hover:opacity-100 transition-opacity leading-none"
                  aria-label="Clear filter"
                >×</button>
              </span>
            )}
          </p>
        </div>
      </div>

      <div className="glass-panel p-4 mb-5">
        <input
          type="text"
          value={search}
          onChange={e => setSearch(e.target.value)}
          placeholder="Search by ticket ID, title or technician..."
          className="w-full bg-transparent text-text-primary placeholder-text-secondary focus:outline-none text-sm"
        />
      </div>

      {!filtered.length ? (
        <div className="text-center py-16">
          <p className="text-text-secondary">{search ? 'No audits match your search.' : 'No audits yet.'}</p>
        </div>
      ) : (
        <>
          <div className="glass-panel overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-text-secondary border-b border-white/10">
                  <th className="text-left px-5 py-3 font-medium">Ticket</th>
                  <th className="text-left px-5 py-3 font-medium">Technician</th>
                  <th className="text-left px-5 py-3 font-medium">Score</th>
                  <th className="text-left px-5 py-3 font-medium">Grade</th>
                  <th className="text-left px-5 py-3 font-medium">Audited</th>
                  <th className="px-5 py-3"></th>
                </tr>
              </thead>
              <tbody>
                {filtered.map(audit => (
                  <tr
                    key={audit.audit_id}
                    className="border-b border-white/5 hover:bg-white/5 transition-colors cursor-pointer"
                    onClick={() => navigate(`/agents/agent-digital-qa/audits/${audit.audit_id}`)}
                  >
                    <td className="px-5 py-3">
                      <div className="text-text-primary font-medium">{audit.ticket_title}</div>
                      <div className="text-xs text-text-secondary">{audit.ticket_id}</div>
                    </td>
                    <td className="px-5 py-3 text-text-secondary">{audit.technician}</td>
                    <td className="px-5 py-3 text-text-primary font-bold">{audit.percentage}%</td>
                    <td className="px-5 py-3"><GradeTag grade={audit.grade} /></td>
                    <td className="px-5 py-3 text-text-secondary">{new Date(audit.audited_at).toLocaleDateString()}</td>
                    <td className="px-5 py-3 text-brand text-xs hover:opacity-80">View →</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {hasMore && !search && !scoreFilter && (
            <div className="mt-4 text-center">
              <button
                onClick={() => fetchPage(page + 1)}
                disabled={loadingMore}
                className="px-6 py-2 rounded-lg bg-white/10 hover:bg-white/15 text-text-primary text-sm font-medium transition-colors disabled:opacity-50"
              >
                {loadingMore ? 'Loading…' : `Load more (${total - audits.length} remaining)`}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
