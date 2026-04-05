import { useEffect, useState, useCallback } from 'react';
import { createAgentClient } from '@/lib/apiClient';
import { useAuth } from '@/contexts/AuthContext';
import { useNavigate } from 'react-router-dom';
import QAHeader from './QAHeader';

const qaClient = createAgentClient('agent-digital-qa');

/* ── Severity badge ──────────────────────────────────────────── */
function SeverityBadge({ severity }) {
  const styles = {
    critical: 'bg-red-500/20 text-red-400 border-red-500/30',
    warning:  'bg-amber-500/20 text-amber-400 border-amber-500/30',
    info:     'bg-sky-500/20 text-sky-400 border-sky-500/30',
  };
  return (
    <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border ${styles[severity] || 'bg-white/10 text-text-secondary border-white/10'}`}>
      {severity}
    </span>
  );
}

/* ── Health indicator ────────────────────────────────────────── */
function HealthDot({ health, size = 'sm' }) {
  const colors = { critical: 'bg-red-500', at_risk: 'bg-amber-500', healthy: 'bg-green-500' };
  const sizes = { sm: 'w-2 h-2', md: 'w-3 h-3' };
  return (
    <span className={`inline-block rounded-full ${colors[health] || 'bg-gray-400'} ${sizes[size]}`}
      style={{ boxShadow: health === 'critical' ? '0 0 8px rgba(239,68,68,0.6)' : health === 'at_risk' ? '0 0 6px rgba(245,158,11,0.5)' : 'none' }}
    />
  );
}

/* ── Category display name ───────────────────────────────────── */
const CATEGORY_LABELS = {
  sla_breach: 'SLA Breach', missing_notes: 'Missing Notes', poor_notes: 'Poor Notes',
  missing_resolution: 'Missing Resolution', incorrect_closure: 'Incorrect Closure',
  scheduling_issue: 'Scheduling Issue', documentation_gap: 'Documentation Gap',
  follow_up_missing: 'Follow-up Missing', lifecycle_violation: 'Lifecycle Violation',
  time_entry_issue: 'Time Entry Issue', handover_incomplete: 'Handover Incomplete',
  email_compliance: 'Email Compliance',
};

const CATEGORY_ICONS = {
  sla_breach: '⏰', missing_notes: '📝', poor_notes: '⚠️', missing_resolution: '❌',
  incorrect_closure: '🚫', scheduling_issue: '📅', documentation_gap: '📋',
  follow_up_missing: '🔄', lifecycle_violation: '🔀', time_entry_issue: '⏱️',
  handover_incomplete: '🤝', email_compliance: '📧',
};

export default function LiveQAPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [analysing, setAnalysing] = useState(false);
  const [selectedHealth, setSelectedHealth] = useState(null);
  const [selectedBoard, setSelectedBoard] = useState(null);
  const [boards, setBoards] = useState([]);
  const [boardsOpen, setBoardsOpen] = useState(false);
  const [expandedTicket, setExpandedTicket] = useState(null);
  const [lastRunResult, setLastRunResult] = useState(null);

  const fetchData = useCallback(async () => {
    try {
      const params = {};
      if (selectedBoard) params.board = selectedBoard;
      if (selectedHealth) params.health = selectedHealth;

      const [statsRes, ticketsRes, boardsRes] = await Promise.all([
        qaClient.get('/live-qa/dashboard', { params: { board: selectedBoard || undefined } }),
        qaClient.get('/live-qa/tickets', { params }),
        qaClient.get('/live-qa/config/boards'),
      ]);
      setStats(statsRes.data);
      setTickets(ticketsRes.data);
      setBoards(boardsRes.data);
    } catch (err) {
      console.error('Failed to load live QA data:', err);
    } finally {
      setLoading(false);
    }
  }, [selectedBoard, selectedHealth]);

  useEffect(() => { fetchData(); }, [fetchData]);

  const runAnalysis = async () => {
    setAnalysing(true);
    setLastRunResult(null);
    try {
      const res = await qaClient.post('/live-qa/analyse');
      setLastRunResult(res.data);
      await fetchData();
    } catch (err) {
      console.error('Live analysis failed:', err);
      setLastRunResult({ status: 'error', error: String(err) });
    } finally {
      setAnalysing(false);
    }
  };

  const healthFilters = [
    { value: null,       label: 'All',      dot: 'bg-white/40' },
    { value: 'critical', label: 'Critical',  dot: 'bg-red-500' },
    { value: 'at_risk',  label: 'At Risk',   dot: 'bg-amber-500' },
    { value: 'healthy',  label: 'Healthy',   dot: 'bg-green-500' },
  ];

  const headerActions = (
    <>
      {/* Board filter */}
      <div className="relative">
        <button onClick={() => setBoardsOpen(o => !o)}
          className={`px-4 py-2 rounded-lg glass-panel text-sm font-semibold transition-colors flex items-center gap-1.5 ${selectedBoard ? 'text-brand' : 'text-text-secondary hover:text-text-primary'}`}
        >
          {selectedBoard || 'All Boards'}
          <svg className={`w-3.5 h-3.5 transition-transform ${boardsOpen ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
          </svg>
        </button>
        {boardsOpen && (
          <div className="absolute left-0 mt-1 z-50 min-w-48 rounded-xl glass-panel border border-white/10 shadow-xl py-1">
            <button onClick={() => { setSelectedBoard(null); setBoardsOpen(false); }}
              className={`w-full text-left px-4 py-2 text-sm hover:bg-white/10 ${!selectedBoard ? 'text-brand font-semibold' : 'text-text-secondary'}`}
            >All Boards</button>
            {boards.filter(b => b.is_enabled).map(b => (
              <button key={b.board_name} onClick={() => { setSelectedBoard(b.board_name); setBoardsOpen(false); }}
                className={`w-full text-left px-4 py-2 text-sm hover:bg-white/10 ${selectedBoard === b.board_name ? 'text-brand font-semibold' : 'text-text-secondary'}`}
              >{b.board_name}</button>
            ))}
          </div>
        )}
      </div>

      {/* Run analysis button */}
      {user?.isSuperadmin && (
        <button onClick={runAnalysis} disabled={analysing}
          className="px-4 py-2 rounded-lg bg-brand/90 hover:bg-brand text-white text-sm font-semibold transition-colors flex items-center gap-2 disabled:opacity-50"
        >
          {analysing ? (
            <><span className="animate-spin inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full" /> Analysing...</>
          ) : (
            <><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg> Run Live Analysis</>
          )}
        </button>
      )}

      {/* Settings */}
      {user?.isSuperadmin && (
        <button onClick={() => navigate('/agents/agent-digital-qa/live-qa/settings')}
          className="px-4 py-2 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors flex items-center gap-1.5"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 01-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z" /></svg>
          Configure
        </button>
      )}
    </>
  );

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <QAHeader activeMode="live-qa" actions={headerActions} />

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : (
        <>
          {/* Run result toast */}
          {lastRunResult && (
            <div className={`mb-6 p-4 rounded-xl border ${lastRunResult.status === 'error' ? 'bg-red-500/10 border-red-500/30' : 'bg-green-500/10 border-green-500/30'}`}>
              <div className="flex items-center justify-between">
                <p className={`text-sm font-semibold ${lastRunResult.status === 'error' ? 'text-red-400' : 'text-green-400'}`}>
                  {lastRunResult.status === 'error' ? '✗ Analysis failed' : `✓ Analysis complete — ${lastRunResult.analysed} tickets analysed across ${lastRunResult.boards_scanned} board(s)`}
                </p>
                <button onClick={() => setLastRunResult(null)} className="text-text-secondary hover:text-text-primary text-sm">✕</button>
              </div>
              {lastRunResult.errors > 0 && (
                <p className="text-xs text-amber-400 mt-1">{lastRunResult.errors} ticket(s) failed analysis</p>
              )}
            </div>
          )}

          {/* KPI Strip */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 mb-8">
            <div className="glass-panel p-5 text-center">
              <p className="text-text-secondary text-xs mb-1.5">Live Tickets</p>
              <p className="text-3xl font-black text-text-primary">{stats?.total_tickets ?? 0}</p>
            </div>
            <div className="glass-panel p-5 text-center cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => setSelectedHealth(selectedHealth === 'critical' ? null : 'critical')}>
              <p className="text-text-secondary text-xs mb-1.5">Critical</p>
              <p className="text-3xl font-black text-red-400">{stats?.critical_tickets ?? 0}</p>
              <p className="text-[10px] text-red-400/60 mt-1">immediate action</p>
            </div>
            <div className="glass-panel p-5 text-center cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => setSelectedHealth(selectedHealth === 'at_risk' ? null : 'at_risk')}>
              <p className="text-text-secondary text-xs mb-1.5">At Risk</p>
              <p className="text-3xl font-black text-amber-400">{stats?.at_risk_tickets ?? 0}</p>
              <p className="text-[10px] text-amber-400/60 mt-1">needs attention</p>
            </div>
            <div className="glass-panel p-5 text-center cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => setSelectedHealth(selectedHealth === 'healthy' ? null : 'healthy')}>
              <p className="text-text-secondary text-xs mb-1.5">Healthy</p>
              <p className="text-3xl font-black text-green-400">{stats?.healthy_tickets ?? 0}</p>
              <p className="text-[10px] text-green-400/60 mt-1">on track</p>
            </div>
            <div className="glass-panel p-5 text-center">
              <p className="text-text-secondary text-xs mb-1.5">Total Flags</p>
              <p className="text-3xl font-black text-purple-400">{stats?.total_flags ?? 0}</p>
            </div>
            <div className="glass-panel p-5 text-center">
              <p className="text-text-secondary text-xs mb-1.5">Last Scan</p>
              <p className="text-sm font-semibold text-text-primary mt-1">
                {stats?.last_analysis_at
                  ? new Date(stats.last_analysis_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                  : '—'}
              </p>
              <p className="text-[10px] text-text-secondary mt-0.5">
                {stats?.last_analysis_at ? new Date(stats.last_analysis_at).toLocaleDateString() : 'Never'}
              </p>
            </div>
          </div>

          {/* Health filter pills */}
          <div className="flex items-center gap-2 mb-6">
            <span className="text-text-secondary text-xs font-semibold mr-1">Filter:</span>
            {healthFilters.map(f => (
              <button key={f.label} onClick={() => setSelectedHealth(f.value)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  selectedHealth === f.value
                    ? 'bg-white/15 text-text-primary border border-white/20'
                    : 'glass-panel text-text-secondary hover:text-text-primary border border-transparent'
                }`}
              >
                <span className={`w-1.5 h-1.5 rounded-full ${f.dot}`} />
                {f.label}
              </button>
            ))}
          </div>

          {/* Flag Category Breakdown */}
          {stats?.flag_category_counts && Object.keys(stats.flag_category_counts).length > 0 && (
            <div className="glass-panel p-6 mb-8">
              <h3 className="text-sm font-bold text-text-primary mb-4">Flag Breakdown by Category</h3>
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3">
                {Object.entries(stats.flag_category_counts).map(([cat, count]) => (
                  <div key={cat} className="bg-white/5 rounded-xl p-3 text-center">
                    <span className="text-lg">{CATEGORY_ICONS[cat] || '🏷️'}</span>
                    <p className="text-xs text-text-secondary mt-1 truncate">{CATEGORY_LABELS[cat] || cat}</p>
                    <p className="text-xl font-black text-text-primary mt-0.5">{count}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Ticket Cards */}
          {tickets.length === 0 ? (
            <div className="glass-panel p-16 text-center">
              <p className="text-4xl mb-4">🔍</p>
              <p className="text-text-primary text-lg font-semibold mb-2">No live tickets analysed yet</p>
              <p className="text-text-secondary text-sm mb-6">
                {boards.some(b => b.is_enabled)
                  ? 'Click "Run Live Analysis" to scan open tickets on enabled boards.'
                  : 'No boards are enabled. Configure boards in settings first.'
                }
              </p>
              {user?.isSuperadmin && boards.some(b => b.is_enabled) && (
                <button onClick={runAnalysis} disabled={analysing}
                  className="px-6 py-3 rounded-xl bg-brand/90 hover:bg-brand text-white font-semibold transition-colors"
                >Run Live Analysis</button>
              )}
            </div>
          ) : (
            <div className="space-y-4">
              {tickets.map(ticket => {
                const isExpanded = expandedTicket === ticket.ticket_id;
                const flags = ticket.flags || [];
                const criticalFlags = flags.filter(f => f.severity === 'critical');
                const warningFlags = flags.filter(f => f.severity === 'warning');
                const infoFlags = flags.filter(f => f.severity === 'info');

                return (
                  <div key={ticket.ticket_id}
                    className={`glass-panel overflow-hidden transition-all duration-300 ${
                      ticket.overall_health === 'critical' ? 'border border-red-500/30 shadow-red-500/10 shadow-lg' :
                      ticket.overall_health === 'at_risk' ? 'border border-amber-500/20' : 'border border-white/5'
                    }`}
                  >
                    {/* Card header */}
                    <div className="p-5 cursor-pointer hover:bg-white/3 transition-colors"
                      onClick={() => setExpandedTicket(isExpanded ? null : ticket.ticket_id)}
                    >
                      <div className="flex items-start gap-4">
                        <HealthDot health={ticket.overall_health} size="md" />
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-3 flex-wrap mb-1">
                            <span className="text-text-primary font-bold text-sm">#{ticket.ticket_id}</span>
                            <h3 className="text-text-primary font-semibold text-sm truncate flex-1">{ticket.ticket_summary}</h3>
                          </div>
                          <div className="flex items-center gap-4 text-xs text-text-secondary flex-wrap">
                            <span>{ticket.client_name}</span>
                            <span>·</span>
                            <span>{ticket.technician || 'Unassigned'}</span>
                            <span>·</span>
                            <span>{ticket.status}</span>
                            {ticket.priority && <><span>·</span><span>P: {ticket.priority}</span></>}
                            {ticket.team && <><span>·</span><span>{ticket.team}</span></>}
                          </div>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          {/* Flag counts */}
                          {criticalFlags.length > 0 && (
                            <span className="flex items-center gap-1 text-xs font-bold text-red-400">
                              <span className="w-4 h-4 rounded-full bg-red-500/20 flex items-center justify-center text-[10px]">{criticalFlags.length}</span>
                              critical
                            </span>
                          )}
                          {warningFlags.length > 0 && (
                            <span className="flex items-center gap-1 text-xs font-bold text-amber-400">
                              <span className="w-4 h-4 rounded-full bg-amber-500/20 flex items-center justify-center text-[10px]">{warningFlags.length}</span>
                              warning
                            </span>
                          )}
                          {infoFlags.length > 0 && (
                            <span className="flex items-center gap-1 text-xs text-sky-400">
                              <span className="w-4 h-4 rounded-full bg-sky-500/20 flex items-center justify-center text-[10px]">{infoFlags.length}</span>
                              info
                            </span>
                          )}
                          {flags.length === 0 && (
                            <span className="text-xs text-green-400 font-semibold">✓ No issues</span>
                          )}
                          <svg className={`w-4 h-4 text-text-secondary transition-transform ${isExpanded ? 'rotate-180' : ''}`}
                            fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                            <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                          </svg>
                        </div>
                      </div>

                      {/* Inline flag pills (collapsed view) */}
                      {!isExpanded && flags.length > 0 && (
                        <div className="flex gap-1.5 mt-3 ml-7 flex-wrap">
                          {flags.slice(0, 6).map((f, i) => (
                            <span key={i} className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-semibold ${
                              f.severity === 'critical' ? 'bg-red-500/15 text-red-400' :
                              f.severity === 'warning' ? 'bg-amber-500/15 text-amber-400' :
                              'bg-sky-500/15 text-sky-400'
                            }`}>
                              {CATEGORY_ICONS[f.category] || '🏷️'} {f.title}
                            </span>
                          ))}
                          {flags.length > 6 && (
                            <span className="text-[10px] text-text-secondary self-center">+{flags.length - 6} more</span>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Expanded detail */}
                    {isExpanded && (
                      <div className="border-t border-white/10">
                        {/* Health summary */}
                        {ticket.health_summary && (
                          <div className="px-5 py-4 bg-white/3">
                            <p className="text-sm text-text-secondary leading-relaxed">{ticket.health_summary}</p>
                          </div>
                        )}

                        {/* SLA info bar */}
                        <div className="px-5 py-3 bg-white/2 flex gap-6 text-xs border-b border-white/5 flex-wrap">
                          {ticket.date_occurred && (
                            <span className="text-text-secondary">
                              Opened: <span className="text-text-primary font-medium">{new Date(ticket.date_occurred).toLocaleString()}</span>
                            </span>
                          )}
                          {ticket.sla_respond_by && (
                            <span className={`${new Date(ticket.sla_respond_by) < new Date() ? 'text-red-400' : 'text-text-secondary'}`}>
                              Respond by: <span className="font-medium">{new Date(ticket.sla_respond_by).toLocaleString()}</span>
                              {new Date(ticket.sla_respond_by) < new Date() && ' ⚠️ BREACHED'}
                            </span>
                          )}
                          {ticket.sla_fix_by && (
                            <span className={`${new Date(ticket.sla_fix_by) < new Date() ? 'text-red-400' : 'text-text-secondary'}`}>
                              Fix by: <span className="font-medium">{new Date(ticket.sla_fix_by).toLocaleString()}</span>
                              {new Date(ticket.sla_fix_by) < new Date() && ' ⚠️ BREACHED'}
                            </span>
                          )}
                          <span className="text-text-secondary">
                            Analysed: <span className="text-text-primary font-medium">{new Date(ticket.analysed_at).toLocaleString()}</span>
                          </span>
                        </div>

                        {/* Flag details */}
                        <div className="p-5 space-y-3">
                          {flags.length === 0 ? (
                            <p className="text-green-400 text-sm font-semibold">✓ No compliance issues detected. Ticket is on track.</p>
                          ) : (
                            flags.map((flag, i) => (
                              <div key={i} className={`p-4 rounded-xl border ${
                                flag.severity === 'critical' ? 'bg-red-500/5 border-red-500/20' :
                                flag.severity === 'warning' ? 'bg-amber-500/5 border-amber-500/20' :
                                'bg-sky-500/5 border-sky-500/20'
                              }`}>
                                <div className="flex items-center gap-2 mb-1.5">
                                  <span className="text-base">{CATEGORY_ICONS[flag.category] || '🏷️'}</span>
                                  <SeverityBadge severity={flag.severity} />
                                  <span className="text-sm font-bold text-text-primary">{flag.title}</span>
                                  <span className="text-[10px] text-text-secondary ml-auto">
                                    {CATEGORY_LABELS[flag.category] || flag.category}
                                  </span>
                                </div>
                                <p className="text-sm text-text-secondary leading-relaxed ml-7">{flag.detail}</p>
                                {flag.field_reference && (
                                  <p className="text-[10px] text-text-secondary/60 mt-1 ml-7">Field: {flag.field_reference}</p>
                                )}
                              </div>
                            ))
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
}
