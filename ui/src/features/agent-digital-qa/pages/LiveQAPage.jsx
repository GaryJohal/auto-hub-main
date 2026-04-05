import { useEffect, useState, useCallback, useRef } from 'react';
import { createAgentClient } from '@/lib/apiClient';
import { useAuth } from '@/contexts/AuthContext';
import { useNavigate } from 'react-router-dom';
import QAHeader from './QAHeader';

const qaClient = createAgentClient('agent-digital-qa');

const POLL_INTERVAL = 30_000; // auto-refresh every 30 seconds

/* ── Severity badge ──────────────────────────────────────────── */
function SeverityBadge({ severity }) {
  const styles = {
    critical: 'bg-red-500/20 text-red-400 border-red-500/30',
    warning:  'bg-amber-500/20 text-amber-400 border-amber-500/30',
    info:     'bg-sky-500/20 text-sky-400 border-sky-500/30',
  };
  return (
    <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border tracking-wider ${styles[severity] || 'bg-white/10 text-text-secondary border-white/10'}`}>
      {severity}
    </span>
  );
}

/* ── Health indicator ────────────────────────────────────────── */
function HealthDot({ health, size = 'sm', pulse = false }) {
  const colors = { critical: 'bg-red-500', at_risk: 'bg-amber-500', healthy: 'bg-green-500' };
  const sizes = { sm: 'w-2 h-2', md: 'w-3 h-3' };
  return (
    <span className="relative inline-flex">
      {pulse && health !== 'healthy' && (
        <span className={`absolute inline-flex h-full w-full rounded-full opacity-40 animate-ping ${colors[health] || 'bg-gray-400'}`} />
      )}
      <span className={`inline-block rounded-full ${colors[health] || 'bg-gray-400'} ${sizes[size]}`} />
    </span>
  );
}

/* ── Live pulse indicator ────────────────────────────────────── */
function LivePulse() {
  return (
    <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-green-400">
      <span className="relative flex h-2 w-2">
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75" />
        <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500" />
      </span>
      Live
    </span>
  );
}

/* ── Category display names ──────────────────────────────────── */
const CATEGORY_LABELS = {
  sla_breach: 'SLA Breach', missing_notes: 'Missing Notes', poor_notes: 'Poor Notes',
  missing_resolution: 'Missing Resolution', incorrect_closure: 'Incorrect Closure',
  scheduling_issue: 'Scheduling Issue', documentation_gap: 'Documentation Gap',
  follow_up_missing: 'Follow-up Missing', lifecycle_violation: 'Lifecycle Violation',
  time_entry_issue: 'Time Entry Issue', handover_incomplete: 'Handover Incomplete',
  email_compliance: 'Email Compliance',
};

/* ── Upsell type labels ──────────────────────────────────────── */
const UPSELL_TYPE_LABELS = {
  license_expiry: 'License Expiry',
  warranty_lifecycle: 'Warranty / Lifecycle',
  service_gap: 'Service Gap',
  cloud_opportunity: 'Cloud Opportunity',
  plan_upgrade: 'Plan Upgrade',
  security_compliance: 'Security & Compliance',
  business_continuity: 'Business Continuity',
};

/* ── Professional SVG icons for categories (no emojis) ───────── */
function CategoryIcon({ category, className = 'w-4 h-4' }) {
  const iconMap = {
    sla_breach: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
    missing_notes: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m6.75 12H9.75m0 0l2.25-2.25M9.75 18.75l2.25 2.25M3 3v18h18" />
      </svg>
    ),
    poor_notes: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" />
      </svg>
    ),
    missing_resolution: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M9.75 9.75l4.5 4.5m0-4.5l-4.5 4.5M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
    incorrect_closure: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636" />
      </svg>
    ),
    scheduling_issue: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 012.25-2.25h13.5A2.25 2.25 0 0121 7.5v11.25m-18 0A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75m-18 0v-7.5A2.25 2.25 0 015.25 9h13.5A2.25 2.25 0 0121 11.25v7.5" />
      </svg>
    ),
    documentation_gap: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h3.75M9 15h3.75M9 18h3.75m3 .75H18a2.25 2.25 0 002.25-2.25V6.108c0-1.135-.845-2.098-1.976-2.192a48.424 48.424 0 00-1.123-.08m-5.801 0c-.065.21-.1.433-.1.664 0 .414.336.75.75.75h4.5a.75.75 0 00.75-.75 2.25 2.25 0 00-.1-.664m-5.8 0A2.251 2.251 0 0113.5 2.25H15a2.25 2.25 0 012.15 1.586m-5.8 0c-.376.023-.75.05-1.124.08C9.095 4.01 8.25 4.973 8.25 6.108V8.25m0 0H4.875c-.621 0-1.125.504-1.125 1.125v11.25c0 .621.504 1.125 1.125 1.125h9.75c.621 0 1.125-.504 1.125-1.125V9.375c0-.621-.504-1.125-1.125-1.125H8.25z" />
      </svg>
    ),
    follow_up_missing: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 12c0-1.232-.046-2.453-.138-3.662a4.006 4.006 0 00-3.7-3.7 48.678 48.678 0 00-7.324 0 4.006 4.006 0 00-3.7 3.7c-.017.22-.032.441-.046.662M19.5 12l3-3m-3 3l-3-3m-12 3c0 1.232.046 2.453.138 3.662a4.006 4.006 0 003.7 3.7 48.656 48.656 0 007.324 0 4.006 4.006 0 003.7-3.7c.017-.22.032-.441.046-.662M4.5 12l3 3m-3-3l-3 3" />
      </svg>
    ),
    lifecycle_violation: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M7.5 21L3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" />
      </svg>
    ),
    time_entry_issue: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z" />
        <path strokeLinecap="round" strokeLinejoin="round" d="M12 6v6" />
      </svg>
    ),
    handover_incomplete: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M7.5 7.5h-.75A2.25 2.25 0 004.5 9.75v7.5a2.25 2.25 0 002.25 2.25h7.5a2.25 2.25 0 002.25-2.25v-7.5a2.25 2.25 0 00-2.25-2.25h-.75m0-3l-3-3m0 0l-3 3m3-3v11.25m6-2.25h.75a2.25 2.25 0 012.25 2.25v7.5a2.25 2.25 0 01-2.25 2.25h-7.5a2.25 2.25 0 01-2.25-2.25v-.75" />
      </svg>
    ),
    email_compliance: (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M21.75 6.75v10.5a2.25 2.25 0 01-2.25 2.25h-15a2.25 2.25 0 01-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0019.5 4.5h-15a2.25 2.25 0 00-2.25 2.25m19.5 0v.243a2.25 2.25 0 01-1.07 1.916l-7.5 4.615a2.25 2.25 0 01-2.36 0L3.32 8.91a2.25 2.25 0 01-1.07-1.916V6.75" />
      </svg>
    ),
  };
  return (
    <span className="text-text-secondary">{iconMap[category] || (
      <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M9.568 3H5.25A2.25 2.25 0 003 5.25v4.318c0 .597.237 1.17.659 1.591l9.581 9.581c.699.699 1.78.872 2.607.33a18.095 18.095 0 005.223-5.223c.542-.827.369-1.908-.33-2.607L11.16 3.66A2.25 2.25 0 009.568 3z" />
        <path strokeLinecap="round" strokeLinejoin="round" d="M6 6h.008v.008H6V6z" />
      </svg>
    )}</span>
  );
}

/* ── Severity color for category icon context ──────────────── */
function CategorySeverityIcon({ category, severity, className = 'w-4 h-4' }) {
  const severityColor = {
    critical: 'text-red-400',
    warning: 'text-amber-400',
    info: 'text-sky-400',
  };
  return (
    <span className={severityColor[severity] || 'text-text-secondary'}>
      <CategoryIcon category={category} className={className} />
    </span>
  );
}

export default function LiveQAPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [analysing, setAnalysing] = useState(false);
  const [selectedHealth, setSelectedHealth] = useState(null);
  const [selectedBoard, setSelectedBoard] = useState(null);
  const [selectedCategory, setSelectedCategory] = useState(null);
  const [boards, setBoards] = useState([]);
  const [boardsOpen, setBoardsOpen] = useState(false);
  const [expandedTicket, setExpandedTicket] = useState(null);
  const [lastRunResult, setLastRunResult] = useState(null);
  const [activeView, setActiveView] = useState('all'); // 'all' | 'coaching' | 'upsell'
  const pollRef = useRef(null);

  const fetchData = useCallback(async (silent = false) => {
    try {
      if (!silent) setLoading(true);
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

  // Initial load + polling
  useEffect(() => {
    fetchData();
    pollRef.current = setInterval(() => fetchData(true), POLL_INTERVAL);
    return () => clearInterval(pollRef.current);
  }, [fetchData]);

  const runAnalysis = async () => {
    setAnalysing(true);
    setLastRunResult(null);
    try {
      const res = await qaClient.post('/live-qa/analyse');
      if (res.data?.status === 'already_running') {
        setLastRunResult({ status: 'info', message: 'Analysis is already running in the background. Results will appear automatically.' });
        return;
      }
      // Analysis is now running in background — show accepted status
      setLastRunResult({ status: 'accepted', message: 'Analysis started. Tickets will update as they are processed.' });
      // Poll for completion
      const pollStatus = setInterval(async () => {
        try {
          const statusRes = await qaClient.get('/live-qa/analyse/status');
          if (!statusRes.data.running) {
            clearInterval(pollStatus);
            setAnalysing(false);
            const result = statusRes.data.last_result;
            if (result) {
              setLastRunResult(result);
            }
            await fetchData();
          } else {
            // Refresh data while analysis runs to show progressive results
            await fetchData(true);
          }
        } catch {
          clearInterval(pollStatus);
          setAnalysing(false);
        }
      }, 5000);
    } catch (err) {
      console.error('Live analysis failed:', err);
      setLastRunResult({ status: 'error', error: String(err) });
      setAnalysing(false);
    }
  };

  // Filter tickets by selected category and active view
  const filteredTickets = tickets.filter(t => {
    if (activeView === 'coaching' && !t.coaching_required) return false;
    if (activeView === 'upsell' && !(t.upsell_count > 0)) return false;
    if (selectedCategory && !(t.flags || []).some(f => f.category === selectedCategory)) return false;
    return true;
  });

  const healthFilters = [
    { value: null,       label: 'All',      dot: 'bg-white/40' },
    { value: 'critical', label: 'Critical',  dot: 'bg-red-500' },
    { value: 'at_risk',  label: 'At Risk',   dot: 'bg-amber-500' },
    { value: 'healthy',  label: 'Healthy',   dot: 'bg-green-500' },
  ];

  const headerActions = (
    <>
      <LivePulse />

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
            <div className={`mb-6 p-4 rounded-xl border ${
              lastRunResult.status === 'error' ? 'bg-red-500/10 border-red-500/30' :
              lastRunResult.status === 'accepted' || lastRunResult.status === 'info' ? 'bg-blue-500/10 border-blue-500/30' :
              'bg-green-500/10 border-green-500/30'
            }`}>
              <div className="flex items-center justify-between">
                <p className={`text-sm font-semibold ${
                  lastRunResult.status === 'error' ? 'text-red-400' :
                  lastRunResult.status === 'accepted' || lastRunResult.status === 'info' ? 'text-blue-400' :
                  'text-green-400'
                }`}>
                  {lastRunResult.status === 'error'
                    ? `Analysis failed: ${lastRunResult.error || 'Unknown error'}`
                    : lastRunResult.status === 'accepted' || lastRunResult.status === 'info'
                    ? lastRunResult.message
                    : `Analysis complete \u2014 ${lastRunResult.analysed} tickets analysed across ${lastRunResult.boards_scanned} board(s)`}
                </p>
                <button onClick={() => setLastRunResult(null)} className="text-text-secondary hover:text-text-primary text-xs font-bold px-2 py-1 rounded hover:bg-white/10">
                  Dismiss
                </button>
              </div>
              {lastRunResult.status === 'accepted' && (
                <div className="flex items-center gap-2 mt-2">
                  <span className="animate-spin inline-block w-3 h-3 border-2 border-blue-400/30 border-t-blue-400 rounded-full" />
                  <p className="text-xs text-blue-400/70">Processing tickets in background...</p>
                </div>
              )}
              {lastRunResult.errors > 0 && (
                <p className="text-xs text-amber-400 mt-1">{lastRunResult.errors} ticket(s) failed analysis</p>
              )}
            </div>
          )}

          {/* KPI Strip */}
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-4 mb-8">
            <KPICard
              label="Live Tickets" value={stats?.total_tickets ?? 0}
              valueColor="text-text-primary"
              active={!selectedHealth && activeView === 'all'}
              onClick={() => { setSelectedHealth(null); setActiveView('all'); }}
            />
            <KPICard
              label="Critical" value={stats?.critical_tickets ?? 0}
              valueColor="text-red-400" subtitle="immediate action"
              subtitleColor="text-red-400/60"
              active={selectedHealth === 'critical'}
              onClick={() => { setActiveView('all'); setSelectedHealth(selectedHealth === 'critical' ? null : 'critical'); }}
              accentBorder={stats?.critical_tickets > 0 ? 'border-red-500/30' : undefined}
            />
            <KPICard
              label="At Risk" value={stats?.at_risk_tickets ?? 0}
              valueColor="text-amber-400" subtitle="needs attention"
              subtitleColor="text-amber-400/60"
              active={selectedHealth === 'at_risk'}
              onClick={() => { setActiveView('all'); setSelectedHealth(selectedHealth === 'at_risk' ? null : 'at_risk'); }}
            />
            <KPICard
              label="Healthy" value={stats?.healthy_tickets ?? 0}
              valueColor="text-green-400" subtitle="on track"
              subtitleColor="text-green-400/60"
              active={selectedHealth === 'healthy'}
              onClick={() => { setActiveView('all'); setSelectedHealth(selectedHealth === 'healthy' ? null : 'healthy'); }}
            />
            <KPICard
              label="Total Flags" value={stats?.total_flags ?? 0}
              valueColor="text-purple-400"
            />
            {/* Coaching Required */}
            <KPICard
              label="Coaching Required"
              value={stats?.coaching_required_count ?? 0}
              valueColor="text-orange-400"
              subtitle="needs training"
              subtitleColor="text-orange-400/60"
              active={activeView === 'coaching'}
              onClick={() => { setSelectedHealth(null); setActiveView(activeView === 'coaching' ? 'all' : 'coaching'); }}
              accentBorder={stats?.coaching_required_count > 0 ? 'border-orange-500/30' : undefined}
            />
            {/* Upsell Opportunity */}
            <KPICard
              label="Upsell Opportunity"
              value={stats?.upsell_opportunity_count ?? 0}
              valueColor="text-emerald-400"
              subtitle="revenue potential"
              subtitleColor="text-emerald-400/60"
              active={activeView === 'upsell'}
              onClick={() => { setSelectedHealth(null); setActiveView(activeView === 'upsell' ? 'all' : 'upsell'); }}
              accentBorder={stats?.upsell_opportunity_count > 0 ? 'border-emerald-500/30' : undefined}
            />
            <div className="glass-panel p-5 text-center">
              <p className="text-text-secondary text-xs mb-1.5">Last Scan</p>
              <p className="text-sm font-semibold text-text-primary mt-1">
                {stats?.last_analysis_at
                  ? new Date(stats.last_analysis_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                  : '\u2014'}
              </p>
              <p className="text-[10px] text-text-secondary mt-0.5">
                {stats?.last_analysis_at ? new Date(stats.last_analysis_at).toLocaleDateString() : 'Never'}
              </p>
            </div>
          </div>

          {/* Active view banner */}
          {activeView !== 'all' && (
            <div className={`mb-6 p-4 rounded-xl border flex items-center justify-between ${
              activeView === 'coaching' ? 'bg-orange-500/10 border-orange-500/30' : 'bg-emerald-500/10 border-emerald-500/30'
            }`}>
              <div className="flex items-center gap-3">
                {activeView === 'coaching' ? (
                  <svg className="w-5 h-5 text-orange-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342M6.75 15a.75.75 0 100-1.5.75.75 0 000 1.5zm0 0v-3.675A55.378 55.378 0 0112 8.443m-7.007 11.55A5.981 5.981 0 006.75 15.75v-1.5" />
                  </svg>
                ) : (
                  <svg className="w-5 h-5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M2.25 18L9 11.25l4.306 4.307a11.95 11.95 0 015.814-5.519l2.74-1.22m0 0l-5.94-2.28m5.94 2.28l-2.28 5.941" />
                  </svg>
                )}
                <div>
                  <p className={`text-sm font-bold ${activeView === 'coaching' ? 'text-orange-400' : 'text-emerald-400'}`}>
                    {activeView === 'coaching' ? 'Coaching Required' : 'Upsell Opportunities'} — Showing {filteredTickets.length} ticket{filteredTickets.length !== 1 ? 's' : ''}
                  </p>
                  <p className="text-xs text-text-secondary mt-0.5">
                    {activeView === 'coaching'
                      ? 'Tickets where technicians need coaching on process, documentation, or compliance.'
                      : 'Tickets with identified MSP service upsell or cross-sell opportunities.'}
                  </p>
                </div>
              </div>
              <button onClick={() => setActiveView('all')} className="text-text-secondary hover:text-text-primary text-xs font-bold px-3 py-1.5 rounded-lg hover:bg-white/10 transition-colors">
                Show All
              </button>
            </div>
          )}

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
            {selectedCategory && (
              <button
                onClick={() => setSelectedCategory(null)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-purple-500/15 text-purple-400 border border-purple-500/30"
              >
                <CategoryIcon category={selectedCategory} className="w-3 h-3" />
                {CATEGORY_LABELS[selectedCategory] || selectedCategory}
                <span className="ml-1 text-purple-300 hover:text-white">&times;</span>
              </button>
            )}
          </div>

          {/* Flag Category Breakdown — clickable cards */}
          {stats?.flag_category_counts && Object.keys(stats.flag_category_counts).length > 0 && (
            <div className="glass-panel p-6 mb-8">
              <h3 className="text-sm font-bold text-text-primary mb-4">Flag Breakdown by Category</h3>
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3">
                {Object.entries(stats.flag_category_counts)
                  .sort(([, a], [, b]) => b - a)
                  .map(([cat, count]) => (
                  <button
                    key={cat}
                    onClick={() => setSelectedCategory(selectedCategory === cat ? null : cat)}
                    className={`rounded-xl p-3 text-center transition-all cursor-pointer ${
                      selectedCategory === cat
                        ? 'bg-purple-500/15 border border-purple-500/40 ring-1 ring-purple-500/20'
                        : 'bg-white/5 border border-transparent hover:bg-white/10 hover:border-white/10'
                    }`}
                  >
                    <span className={`flex justify-center mb-1 ${selectedCategory === cat ? 'text-purple-400' : 'text-text-secondary'}`}>
                      <CategoryIcon category={cat} className="w-5 h-5" />
                    </span>
                    <p className="text-xs text-text-secondary mt-1 truncate">{CATEGORY_LABELS[cat] || cat}</p>
                    <p className="text-xl font-black text-text-primary mt-0.5">{count}</p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Ticket Cards */}
          {filteredTickets.length === 0 ? (
            <div className="glass-panel p-16 text-center">
              <div className="flex justify-center mb-4">
                <svg className="w-12 h-12 text-text-secondary/40" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
                </svg>
              </div>
              {selectedCategory ? (
                <>
                  <p className="text-text-primary text-lg font-semibold mb-2">No tickets with {CATEGORY_LABELS[selectedCategory] || selectedCategory} flags</p>
                  <p className="text-text-secondary text-sm mb-6">Try clearing the category filter to see all tickets.</p>
                  <button onClick={() => setSelectedCategory(null)} className="px-6 py-3 rounded-xl glass-panel text-text-primary font-semibold transition-colors hover:bg-white/10">Clear Filter</button>
                </>
              ) : (
                <>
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
                </>
              )}
            </div>
          ) : (
            <div className="space-y-3">
              {filteredTickets.map(ticket => {
                const isExpanded = expandedTicket === ticket.ticket_id;
                const flags = ticket.flags || [];
                const criticalFlags = flags.filter(f => f.severity === 'critical');
                const warningFlags = flags.filter(f => f.severity === 'warning');
                const infoFlags = flags.filter(f => f.severity === 'info');
                const coachingReasons = ticket.coaching_reasons || [];
                const upsellOpportunities = ticket.upsell_opportunities || [];

                return (
                  <div key={ticket.ticket_id}
                    className={`glass-panel overflow-hidden transition-all duration-200 ${
                      ticket.overall_health === 'critical' ? 'border border-red-500/30 shadow-red-500/10 shadow-lg' :
                      ticket.overall_health === 'at_risk' ? 'border border-amber-500/20' : 'border border-white/5'
                    }`}
                  >
                    {/* Card header — clickable */}
                    <div className="p-5 cursor-pointer hover:bg-white/[0.02] transition-colors select-none"
                      onClick={() => setExpandedTicket(isExpanded ? null : ticket.ticket_id)}
                    >
                      <div className="flex items-start gap-4">
                        <div className="mt-1">
                          <HealthDot health={ticket.overall_health} size="md" pulse={ticket.overall_health === 'critical'} />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-3 flex-wrap mb-1">
                            <span className="text-text-primary font-bold text-sm">#{ticket.ticket_id}</span>
                            <h3 className="text-text-primary font-semibold text-sm truncate flex-1">{ticket.ticket_summary}</h3>
                          </div>
                          <div className="flex items-center gap-2 text-xs text-text-secondary flex-wrap">
                            <span>{ticket.client_name}</span>
                            <span className="text-white/20">&middot;</span>
                            <span>{ticket.technician || 'Unassigned'}</span>
                            <span className="text-white/20">&middot;</span>
                            <span>{ticket.status}</span>
                            {ticket.priority && <><span className="text-white/20">&middot;</span><span>P: {ticket.priority}</span></>}
                            {ticket.team && <><span className="text-white/20">&middot;</span><span>{ticket.team}</span></>}
                          </div>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          {criticalFlags.length > 0 && (
                            <span className="flex items-center gap-1 text-xs font-bold text-red-400">
                              <span className="w-5 h-5 rounded-full bg-red-500/20 flex items-center justify-center text-[10px] font-black">{criticalFlags.length}</span>
                              critical
                            </span>
                          )}
                          {warningFlags.length > 0 && (
                            <span className="flex items-center gap-1 text-xs font-bold text-amber-400">
                              <span className="w-5 h-5 rounded-full bg-amber-500/20 flex items-center justify-center text-[10px] font-black">{warningFlags.length}</span>
                              warning
                            </span>
                          )}
                          {infoFlags.length > 0 && (
                            <span className="flex items-center gap-1 text-xs text-sky-400">
                              <span className="w-5 h-5 rounded-full bg-sky-500/20 flex items-center justify-center text-[10px] font-black">{infoFlags.length}</span>
                              info
                            </span>
                          )}
                          {flags.length === 0 && (
                            <span className="text-xs text-green-400 font-semibold flex items-center gap-1">
                              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}><path strokeLinecap="round" strokeLinejoin="round" d="M4.5 12.75l6 6 9-13.5" /></svg>
                              No issues
                            </span>
                          )}
                          {ticket.coaching_required && (
                            <span className="flex items-center gap-1 text-xs font-bold text-orange-400 bg-orange-500/15 px-2 py-0.5 rounded-lg">
                              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342M6.75 15a.75.75 0 100-1.5.75.75 0 000 1.5zm0 0v-3.675A55.378 55.378 0 0112 8.443m-7.007 11.55A5.981 5.981 0 006.75 15.75v-1.5" /></svg>
                              Coaching
                            </span>
                          )}
                          {ticket.upsell_count > 0 && (
                            <span className="flex items-center gap-1 text-xs font-bold text-emerald-400 bg-emerald-500/15 px-2 py-0.5 rounded-lg">
                              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M2.25 18L9 11.25l4.306 4.307a11.95 11.95 0 015.814-5.519l2.74-1.22m0 0l-5.94-2.28m5.94 2.28l-2.28 5.941" /></svg>
                              {ticket.upsell_count} Upsell{ticket.upsell_count > 1 ? 's' : ''}
                            </span>
                          )}
                          <svg className={`w-4 h-4 text-text-secondary transition-transform duration-200 ${isExpanded ? 'rotate-180' : ''}`}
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
                              <CategoryIcon category={f.category} className="w-3 h-3" />
                              {f.title}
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
                          <div className="px-5 py-4 bg-white/[0.02]">
                            <div className="flex items-start gap-2">
                              <svg className="w-4 h-4 text-text-secondary mt-0.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                                <path strokeLinecap="round" strokeLinejoin="round" d="M11.25 11.25l.041-.02a.75.75 0 011.063.852l-.708 2.836a.75.75 0 001.063.853l.041-.021M21 12a9 9 0 11-18 0 9 9 0 0118 0zm-9-3.75h.008v.008H12V8.25z" />
                              </svg>
                              <p className="text-sm text-text-secondary leading-relaxed">{ticket.health_summary}</p>
                            </div>
                          </div>
                        )}

                        {/* Ticket metadata grid */}
                        <div className="px-5 py-4 bg-white/[0.01] border-b border-white/5">
                          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-4 text-xs">
                            <MetaField label="Ticket ID" value={`#${ticket.ticket_id}`} />
                            <MetaField label="Client" value={ticket.client_name || '\u2014'} />
                            <MetaField label="Technician" value={ticket.technician || 'Unassigned'} />
                            <MetaField label="Status" value={ticket.status || '\u2014'} />
                            <MetaField label="Priority" value={ticket.priority ? `P${ticket.priority}` : '\u2014'} />
                            <MetaField label="Team" value={ticket.team || '\u2014'} />
                          </div>
                        </div>

                        {/* SLA info bar */}
                        <div className="px-5 py-3 bg-white/[0.01] flex gap-6 text-xs border-b border-white/5 flex-wrap">
                          {ticket.date_occurred && (
                            <SLAField label="Opened" value={new Date(ticket.date_occurred).toLocaleString()} />
                          )}
                          {ticket.sla_respond_by && (
                            <SLAField
                              label="Respond by"
                              value={new Date(ticket.sla_respond_by).toLocaleString()}
                              breached={new Date(ticket.sla_respond_by) < new Date()}
                            />
                          )}
                          {ticket.sla_fix_by && (
                            <SLAField
                              label="Fix by"
                              value={new Date(ticket.sla_fix_by).toLocaleString()}
                              breached={new Date(ticket.sla_fix_by) < new Date()}
                            />
                          )}
                          <SLAField label="Analysed" value={new Date(ticket.analysed_at).toLocaleString()} />
                        </div>

                        {/* Flag details */}
                        <div className="p-5 space-y-3">
                          <h4 className="text-xs font-bold text-text-secondary uppercase tracking-wider mb-3">
                            Compliance Flags ({flags.length})
                          </h4>
                          {flags.length === 0 ? (
                            <p className="text-green-400 text-sm font-semibold flex items-center gap-2">
                              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
                              No compliance issues detected. Ticket is on track.
                            </p>
                          ) : (
                            flags.map((flag, i) => (
                              <div key={i} className={`p-4 rounded-xl border ${
                                flag.severity === 'critical' ? 'bg-red-500/5 border-red-500/20' :
                                flag.severity === 'warning' ? 'bg-amber-500/5 border-amber-500/20' :
                                'bg-sky-500/5 border-sky-500/20'
                              }`}>
                                <div className="flex items-center gap-2 mb-1.5">
                                  <CategorySeverityIcon category={flag.category} severity={flag.severity} className="w-4 h-4" />
                                  <SeverityBadge severity={flag.severity} />
                                  <span className="text-sm font-bold text-text-primary">{flag.title}</span>
                                  <span className="text-[10px] text-text-secondary ml-auto font-medium">
                                    {CATEGORY_LABELS[flag.category] || flag.category}
                                  </span>
                                </div>
                                <p className="text-sm text-text-secondary leading-relaxed ml-6">{flag.detail}</p>
                                {flag.field_reference && (
                                  <p className="text-[10px] text-text-secondary/50 mt-1.5 ml-6 font-mono">
                                    Field reference: {flag.field_reference}
                                  </p>
                                )}
                              </div>
                            ))
                          )}
                        </div>

                        {/* ── Coaching Required Section ────────────────── */}
                        {coachingReasons.length > 0 && (
                          <div className="p-5 border-t border-white/10">
                            <h4 className="text-xs font-bold text-orange-400 uppercase tracking-wider mb-3 flex items-center gap-2">
                              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                                <path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342M6.75 15a.75.75 0 100-1.5.75.75 0 000 1.5zm0 0v-3.675A55.378 55.378 0 0112 8.443m-7.007 11.55A5.981 5.981 0 006.75 15.75v-1.5" />
                              </svg>
                              Coaching Required ({coachingReasons.length})
                            </h4>
                            {coachingReasons.map((reason, i) => (
                              <div key={i} className="p-4 rounded-xl bg-orange-500/5 border border-orange-500/20 mb-2">
                                <div className="flex items-center gap-2 mb-1.5">
                                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border tracking-wider ${
                                    reason.severity === 'critical' ? 'bg-red-500/20 text-red-400 border-red-500/30' : 'bg-amber-500/20 text-amber-400 border-amber-500/30'
                                  }`}>{reason.severity}</span>
                                  <span className="text-sm font-bold text-text-primary">{reason.title}</span>
                                  <span className="text-[10px] text-orange-400/70 ml-auto font-semibold px-2 py-0.5 rounded-full bg-orange-500/10">
                                    {reason.coaching_type}
                                  </span>
                                </div>
                                <p className="text-sm text-text-secondary leading-relaxed ml-6">{reason.detail}</p>
                              </div>
                            ))}
                          </div>
                        )}

                        {/* ── Upsell Opportunities Section ────────────── */}
                        {upsellOpportunities.length > 0 && (
                          <div className="p-5 border-t border-white/10">
                            <h4 className="text-xs font-bold text-emerald-400 uppercase tracking-wider mb-3 flex items-center gap-2">
                              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                                <path strokeLinecap="round" strokeLinejoin="round" d="M2.25 18L9 11.25l4.306 4.307a11.95 11.95 0 015.814-5.519l2.74-1.22m0 0l-5.94-2.28m5.94 2.28l-2.28 5.941" />
                              </svg>
                              Upsell Opportunities ({upsellOpportunities.length})
                            </h4>
                            {upsellOpportunities.map((opp, i) => (
                              <div key={i} className="p-4 rounded-xl bg-emerald-500/5 border border-emerald-500/20 mb-2">
                                <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                                  <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase border tracking-wider bg-emerald-500/20 text-emerald-400 border-emerald-500/30">
                                    {UPSELL_TYPE_LABELS[opp.type] || opp.type}
                                  </span>
                                  <span className="text-sm font-bold text-text-primary">{opp.title}</span>
                                  <span className="ml-auto flex items-center gap-2">
                                    {opp.confidence && (
                                      <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${
                                        opp.confidence === 'high' ? 'bg-green-500/15 text-green-400' :
                                        opp.confidence === 'medium' ? 'bg-amber-500/15 text-amber-400' :
                                        'bg-gray-500/15 text-gray-400'
                                      }`}>{opp.confidence}</span>
                                    )}
                                    {opp.estimated_value && (
                                      <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${
                                        opp.estimated_value === 'premium' ? 'bg-purple-500/15 text-purple-400' :
                                        opp.estimated_value === 'high' ? 'bg-emerald-500/15 text-emerald-400' :
                                        opp.estimated_value === 'medium' ? 'bg-sky-500/15 text-sky-400' :
                                        'bg-gray-500/15 text-gray-400'
                                      }`}>💰 {opp.estimated_value}</span>
                                    )}
                                    {opp.urgency && (
                                      <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${
                                        opp.urgency === 'immediate' ? 'bg-red-500/15 text-red-400' :
                                        opp.urgency === 'short_term' ? 'bg-amber-500/15 text-amber-400' :
                                        'bg-sky-500/15 text-sky-400'
                                      }`}>{opp.urgency === 'short_term' ? 'Short Term' : opp.urgency === 'long_term' ? 'Long Term' : 'Immediate'}</span>
                                    )}
                                  </span>
                                </div>
                                <p className="text-sm text-text-secondary leading-relaxed ml-6">{opp.detail}</p>
                                {opp.evidence && (
                                  <p className="text-[10px] text-emerald-400/50 mt-1.5 ml-6 font-mono">
                                    Evidence: {opp.evidence}
                                  </p>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* Footer — auto-refresh indicator */}
          <div className="mt-8 text-center">
            <p className="text-[10px] text-text-secondary/50">
              Auto-refreshing every {POLL_INTERVAL / 1000}s &middot; {filteredTickets.length} ticket{filteredTickets.length !== 1 ? 's' : ''} shown
              {selectedCategory && ` \u2014 filtered by ${CATEGORY_LABELS[selectedCategory] || selectedCategory}`}
            </p>
          </div>
        </>
      )}
    </div>
  );
}

/* ── Sub-components ──────────────────────────────────────────── */

function KPICard({ label, value, valueColor = 'text-text-primary', subtitle, subtitleColor, active, onClick, accentBorder }) {
  return (
    <div
      className={`glass-panel p-5 text-center transition-all ${onClick ? 'cursor-pointer hover:bg-white/5' : ''} ${
        active ? 'ring-1 ring-white/20 bg-white/5' : ''
      } ${accentBorder || ''}`}
      onClick={onClick}
    >
      <p className="text-text-secondary text-xs mb-1.5">{label}</p>
      <p className={`text-3xl font-black ${valueColor}`}>{value}</p>
      {subtitle && <p className={`text-[10px] mt-1 ${subtitleColor || 'text-text-secondary/60'}`}>{subtitle}</p>}
    </div>
  );
}

function MetaField({ label, value }) {
  return (
    <div>
      <p className="text-text-secondary/60 text-[10px] uppercase tracking-wider mb-0.5">{label}</p>
      <p className="text-text-primary font-medium text-xs">{value}</p>
    </div>
  );
}

function SLAField({ label, value, breached = false }) {
  return (
    <span className={breached ? 'text-red-400' : 'text-text-secondary'}>
      {label}: <span className="font-medium">{value}</span>
      {breached && (
        <span className="ml-1.5 text-[10px] font-bold uppercase bg-red-500/20 text-red-400 px-1.5 py-0.5 rounded">Breached</span>
      )}
    </span>
  );
}
