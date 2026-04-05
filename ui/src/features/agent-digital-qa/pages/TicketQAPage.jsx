import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';
import { useAuth } from '@/contexts/AuthContext';
import QAHeader from './QAHeader';

const qaClient = createAgentClient('agent-digital-qa');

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

export default function TicketQAPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [dashboard, setDashboard] = useState(null);
  const [partners, setPartners] = useState(null);
  const [loading, setLoading] = useState(true);
  const [boards, setBoards] = useState([]);
  const [selectedBoard, setSelectedBoard] = useState(null);
  const [boardsOpen, setBoardsOpen] = useState(false);
  const boardsRef = useRef(null);

  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(e) {
      if (boardsRef.current && !boardsRef.current.contains(e.target)) {
        setBoardsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Fetch boards list once
  useEffect(() => {
    qaClient.get('/boards')
      .then(res => setBoards(res.data))
      .catch(err => console.error('Failed to load boards:', err));
  }, []);

  // Fetch dashboard data — re-run when selectedBoard changes
  useEffect(() => {
    setLoading(true);
    const params = selectedBoard ? { board: selectedBoard } : {};
    Promise.all([
      qaClient.get('/dashboard', { params }),
      qaClient.get('/dashboard/partners', { params }),
    ])
      .then(([dashRes, partRes]) => {
        setDashboard(dashRes.data);
        setPartners(partRes.data);
      })
      .catch(err => console.error('Failed to load ticket QA dashboard:', err))
      .finally(() => setLoading(false));
  }, [selectedBoard]);

  const dist    = dashboard?.score_distribution ?? {};
  const total   = dashboard?.total_audits ?? 0;
  const alerts  = dashboard?.halo_alerts ?? {};

  const headerActions = (
    <>
      {/* Boards dropdown */}
      <div className="relative" ref={boardsRef}>
        <button
          onClick={() => setBoardsOpen(o => !o)}
          className={`px-4 py-2 rounded-lg glass-panel text-sm font-semibold transition-colors flex items-center gap-1.5 ${
            selectedBoard ? 'text-brand' : 'text-text-secondary hover:text-text-primary'
          }`}
        >
          {selectedBoard ? selectedBoard : 'Boards'}
          <svg className={`w-3.5 h-3.5 transition-transform ${boardsOpen ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
          </svg>
        </button>
        {boardsOpen && (
          <div className="absolute left-0 mt-1 z-50 min-w-45 rounded-xl glass-panel border border-white/10 shadow-xl py-1 overflow-hidden">
            <button
              onClick={() => { setSelectedBoard(null); setBoardsOpen(false); }}
              className={`w-full text-left px-4 py-2 text-sm transition-colors hover:bg-white/10 ${
                !selectedBoard ? 'text-brand font-semibold' : 'text-text-secondary'
              }`}
            >
              All Boards
            </button>
            {boards.map(b => (
              <button
                key={b.board_name}
                onClick={() => { setSelectedBoard(b.board_name); setBoardsOpen(false); }}
                className={`w-full text-left px-4 py-2 text-sm transition-colors hover:bg-white/10 ${
                  selectedBoard === b.board_name ? 'text-brand font-semibold' : 'text-text-secondary'
                }`}
              >
                <span className="block truncate">{b.board_name}</span>
                <span className="text-xs text-text-secondary">{b.total_audits} audits · {b.average_score}%</span>
              </button>
            ))}
          </div>
        )}
      </div>
      <button
        onClick={() => navigate('/agents/agent-digital-qa/audits')}
        className="px-4 py-2 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors"
      >
        All Audits
      </button>
      {user?.isSuperadmin && (
        <button
          onClick={() => navigate('/agents/agent-digital-qa/thresholds')}
          className="px-4 py-2 rounded-lg glass-panel text-sm font-semibold text-purple-400 hover:text-purple-300 transition-colors flex items-center gap-1.5"
        >
          <span className="inline-block w-2 h-2 rounded-full bg-purple-400" />
          Actions {alerts.total > 0 && <span className="ml-0.5">({alerts.total})</span>}
        </button>
      )}
      {user?.isSuperadmin && (
        <button
          onClick={() => navigate('/agents/agent-digital-qa/ticket-qa/settings')}
          className="px-4 py-2 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors flex items-center gap-1.5"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 01-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z" /></svg>
          Settings
        </button>
      )}
    </>
  );

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <QAHeader activeMode="ticket-qa" actions={headerActions} />

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : (
        <>
          {/* KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-7 gap-4 mb-8">
            <div className="glass-panel p-5">
              <p className="text-text-secondary text-sm mb-1">Total Audits</p>
              <p className="text-3xl font-black text-text-primary">{total}</p>
            </div>
            <div className="glass-panel p-5">
              <p className="text-text-secondary text-sm mb-1">Average Score</p>
              <p className="text-3xl font-black text-text-primary">{dashboard?.average_percentage ?? 0}%</p>
            </div>
            <div
              className="glass-panel p-5 cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => navigate('/agents/agent-digital-qa/audits?score=good')}
            >
              <p className="text-text-secondary text-sm mb-1">Good</p>
              <p className="text-3xl font-black text-green-400">{(dist.excellent ?? 0) + (dist.good ?? 0)}</p>
              <p className="text-xs text-text-secondary mt-1">≥70% · click to view</p>
            </div>
            <div
              className="glass-panel p-5 cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => navigate('/agents/agent-digital-qa/audits?score=below70')}
            >
              <p className="text-text-secondary text-sm mb-1">Needs Improvement</p>
              <p className="text-3xl font-black text-amber-400">{dashboard?.below_70_count ?? 0}</p>
              <p className="text-xs text-text-secondary mt-1">
                {total > 0 ? Math.round(((dashboard?.below_70_count ?? 0) / total) * 100) : 0}% of total · click to view
              </p>
            </div>
            <div
              className="glass-panel p-5 cursor-pointer hover:bg-white/5 transition-colors border border-orange-500/20"
              onClick={() => navigate('/agents/agent-digital-qa/thresholds')}
            >
              <p className="text-text-secondary text-sm mb-1 flex items-center gap-1.5">
                <svg className="w-3.5 h-3.5 text-orange-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342M6.75 15a.75.75 0 100-1.5.75.75 0 000 1.5zm0 0v-3.675A55.378 55.378 0 0112 8.443m-7.007 11.55A5.981 5.981 0 006.75 15.75v-1.5" /></svg>
                Coaching Required
              </p>
              <p className="text-3xl font-black text-orange-400">{alerts.coaching_count ?? 0}</p>
              <p className="text-xs text-text-secondary mt-1">technicians flagged</p>
            </div>
            <div
              className="glass-panel p-5 cursor-pointer hover:bg-white/5 transition-colors border border-emerald-500/20"
              onClick={() => navigate('/agents/agent-digital-qa/thresholds')}
            >
              <p className="text-text-secondary text-sm mb-1 flex items-center gap-1.5">
                <svg className="w-3.5 h-3.5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M2.25 18L9 11.25l4.306 4.307a11.95 11.95 0 015.814-5.519l2.74-1.22m0 0l-5.94-2.28m5.94 2.28l-2.28 5.941" /></svg>
                Upsell Opportunity
              </p>
              <p className="text-3xl font-black text-emerald-400">{alerts.upsell_count ?? 0}</p>
              <p className="text-xs text-text-secondary mt-1">revenue opportunities</p>
            </div>
            <div
              className="glass-panel p-5 cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => navigate('/agents/agent-digital-qa/thresholds')}
            >
              <p className="text-text-secondary text-sm mb-1">Actionables</p>
              <p className="text-3xl font-black text-purple-400">{alerts.total ?? 0}</p>
              <p className="text-xs text-text-secondary mt-1">
                {alerts.coaching_count ?? 0} coaching · {alerts.upsell_count ?? 0} revenue opp{(alerts.upsell_count ?? 0) !== 1 ? 's' : ''}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
            {/* Score Distribution */}
            <div className="glass-panel p-6">
              <h2 className="text-lg font-bold text-text-primary mb-4">Score Distribution</h2>
              {total === 0 ? (
                <p className="text-text-secondary text-sm">No audits yet.</p>
              ) : (
                <div className="space-y-3">
                  {[
                    { label: 'Excellent (≥90%)',           key: 'excellent',         color: 'bg-green-500' },
                    { label: 'Good (70–89%)',               key: 'good',              color: 'bg-blue-500' },
                    { label: 'Needs Improvement (50–69%)',  key: 'needs_improvement', color: 'bg-amber-500' },
                    { label: 'Poor (<50%)',                 key: 'poor',              color: 'bg-red-500' },
                  ].map(({ label, key, color }) => {
                    const count = dist[key] ?? 0;
                    const pct = total > 0 ? Math.round((count / total) * 100) : 0;
                    return (
                      <div key={key}>
                        <div className="flex justify-between text-sm mb-1">
                          <span className="text-text-secondary">{label}</span>
                          <span className="text-text-primary font-semibold">{count}</span>
                        </div>
                        <div className="h-2 rounded-full bg-white/10">
                          <div className={`h-2 rounded-full ${color}`} style={{ width: `${pct}%`, transition: 'width 0.6s ease' }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Top Technicians */}
            <div
              className="glass-panel p-6 cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => navigate('/agents/agent-digital-qa/technicians')}
            >
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-bold text-text-primary">Top Technicians</h2>
                <span className="text-xs text-text-secondary">View all →</span>
              </div>
              {!dashboard?.top_technicians?.length ? (
                <p className="text-text-secondary text-sm">No data yet.</p>
              ) : (
                <div className="space-y-3">
                  {dashboard.top_technicians.map((t, i) => (
                    <div key={t.technician} className="flex items-center gap-3">
                      <span className="text-text-secondary text-sm w-5 text-right">{i + 1}.</span>
                      <div className="flex-1 min-w-0">
                        <p className="text-text-primary text-sm font-semibold truncate">{t.technician}</p>
                        <p className="text-text-secondary text-xs">{t.total_audits} audit{t.total_audits !== 1 ? 's' : ''}</p>
                      </div>
                      <span className="text-sm font-bold text-brand">{t.average_score}%</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* HaloPSA Alerts */}
          {alerts.total > 0 && (
            <div className="glass-panel p-6 mb-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-bold text-text-primary">Recent Actionables</h2>
                <button
                  onClick={() => navigate('/agents/agent-digital-qa/thresholds')}
                  className="text-sm text-purple-400 hover:opacity-80 transition-opacity"
                >
                  View all →
                </button>
              </div>
              <div className="space-y-2">
                {(alerts.recent ?? []).map(alert => (
                  <div key={alert.id} className="flex items-start gap-3 p-3 rounded-lg bg-white/5">
                    <span className={`mt-0.5 px-2 py-0.5 rounded text-xs font-semibold shrink-0 ${
                      alert.type === 'coaching'
                        ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                        : 'bg-purple-500/20 text-purple-400 border border-purple-500/30'
                    }`}>
                      {alert.type === 'coaching' ? 'Coaching' : 'Upsell'}
                    </span>
                    <div className="flex-1 min-w-0">
                      <p className="text-text-primary text-sm font-medium truncate">{alert.summary}</p>
                      <p className="text-text-secondary text-xs mt-0.5">
                        {alert.halo_ticket_ref && <span className="mr-2">Ref: {alert.halo_ticket_ref}</span>}
                        {new Date(alert.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Partners */}
          <div className="glass-panel p-6 mb-6 border border-cyan-500/20">
            <div className="mb-5">
              <h2 className="text-lg font-bold text-text-primary">Partners</h2>
              <p className="text-text-secondary text-xs mt-0.5">
                {partners?.total_partners ?? 0} partners · {partners?.total_audits ?? 0} audits · {partners?.average_percentage ?? 0}% overall avg
              </p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
              {(partners?.partners ?? []).map(p => {
                const d = p.score_distribution;
                return (
                  <div
                    key={p.client_name}
                    className="bg-white/5 rounded-xl p-4 cursor-pointer hover:bg-white/10 transition-colors"
                    onClick={() => navigate(`/agents/agent-digital-qa/partners/${encodeURIComponent(p.client_name)}`)}
                  >
                    <p className="text-text-primary text-sm font-semibold truncate mb-1">{p.client_name}</p>
                    <p className="text-cyan-400 text-2xl font-black">{p.average_percentage}%</p>
                    <p className="text-text-secondary text-xs mt-1">{p.total_audits} audits</p>
                    <div className="flex gap-1 mt-2">
                      {[
                        { key: 'excellent',         color: 'bg-green-500' },
                        { key: 'good',              color: 'bg-blue-500' },
                        { key: 'needs_improvement', color: 'bg-amber-500' },
                        { key: 'poor',              color: 'bg-red-500' },
                      ].map(({ key, color }) => {
                        const pct = p.total_audits > 0 ? ((d[key] ?? 0) / p.total_audits) * 100 : 0;
                        return pct > 0 ? (
                          <div key={key} className={`h-1 rounded-full ${color}`} style={{ width: `${pct}%` }} />
                        ) : null;
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Recent Audits */}
          <div className="glass-panel p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-text-primary">Recent Audits</h2>
              {total > 0 && (
                <button
                  onClick={() => navigate('/agents/agent-digital-qa/audits')}
                  className="text-sm text-brand hover:opacity-80 transition-opacity"
                >
                  View all →
                </button>
              )}
            </div>
            {!dashboard?.recent_audits?.length ? (
              <div className="text-center py-10">
                <p className="text-text-secondary">No audits yet.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-text-secondary border-b border-white/10">
                      <th className="text-left pb-3 font-medium">Ticket</th>
                      <th className="text-left pb-3 font-medium">Technician</th>
                      <th className="text-left pb-3 font-medium">Score</th>
                      <th className="text-left pb-3 font-medium">Grade</th>
                      <th className="text-left pb-3 font-medium">Date</th>
                      <th className="text-left pb-3 font-medium"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {dashboard.recent_audits.map(audit => (
                      <tr key={audit.audit_id} className="border-b border-white/5 hover:bg-white/5 transition-colors">
                        <td className="py-3 text-text-primary font-medium">
                          <div>{audit.ticket_title}</div>
                          <div className="text-xs text-text-secondary">{audit.ticket_id}</div>
                        </td>
                        <td className="py-3 text-text-secondary">{audit.technician}</td>
                        <td className="py-3 text-text-primary font-bold">{audit.percentage}%</td>
                        <td className="py-3"><GradeTag grade={audit.grade} /></td>
                        <td className="py-3 text-text-secondary">
                          {new Date(audit.audited_at).toLocaleDateString()}
                        </td>
                        <td className="py-3">
                          <button
                            onClick={() => navigate(`/agents/agent-digital-qa/audits/${audit.audit_id}`)}
                            className="text-brand text-xs hover:opacity-80 transition-opacity"
                          >
                            View →
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

    </div>
  );
}
