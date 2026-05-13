import { useEffect, useState, useCallback, useRef } from 'react';
import { createAgentClient } from '@/lib/apiClient';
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
  email_compliance: 'Email Compliance', upsell_opportunity: 'Upsell Opportunity',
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

const BOARD_OPTIONS = ['All Boards', 'MSP Business - Helpdesk', 'Support Team'];

export default function LiveQAPage() {
  const [stats, setStats] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [analysing, setAnalysing] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [showBoardWarning, setShowBoardWarning] = useState(false);
  const [filterHealth, setFilterHealth] = useState(null);
  const [filterBoard, setFilterBoard] = useState(null);
  const [selectedBoard, setSelectedBoard] = useState(null);
  const [selectedCategory, setSelectedCategory] = useState(null);
  const [boardsOpen, setBoardsOpen] = useState(false);
  const [expandedTicket, setExpandedTicket] = useState(null);
  const [lastRunResult, setLastRunResult] = useState(null);
  const pollRef = useRef(null);
  const filterBoardRef = useRef(filterBoard);
  const filterHealthRef = useRef(filterHealth);
  const fetchSeqRef = useRef(0); // incremented on every fetch; stale responses are discarded
  // Keep filter refs in sync every render
  filterBoardRef.current = filterBoard;
  filterHealthRef.current = filterHealth;

  const fetchData = useCallback(async (silent = false) => {
    const seq = ++fetchSeqRef.current;
    try {
      if (!silent) setLoading(true);
      const apiBoard = filterBoardRef.current || undefined;
      const params = {};
      if (apiBoard) params.board = apiBoard;
      if (filterHealthRef.current) params.health = filterHealthRef.current;

      const [statsRes, ticketsRes] = await Promise.all([
        qaClient.get('/live-qa/dashboard', { params: { board: apiBoard } }),
        qaClient.get('/live-qa/tickets', { params }),
      ]);

      // Discard if a newer fetch has already been started
      if (seq !== fetchSeqRef.current) return;

      setStats(statsRes.data);
      setTickets(ticketsRes.data);

    } catch (err) {
      console.error('Failed to load live QA data:', err);
    } finally {
      if (seq === fetchSeqRef.current) setLoading(false);
    }
  }, []); // Stable — reads filter values from refs, never stale

  // Mount: initial load + 30s polling
  useEffect(() => {
    fetchData();
    pollRef.current = setInterval(() => fetchData(true), POLL_INTERVAL);
    return () => clearInterval(pollRef.current);
  }, [fetchData]);

  // Explicit re-fetch whenever a filter changes
  const isFirstRender = useRef(true);
  useEffect(() => {
    if (isFirstRender.current) { isFirstRender.current = false; return; }
    fetchData();
  }, [filterBoard, filterHealth, fetchData]);

  const runAnalysis = async (silent = false) => {
    if (analysing) return;
    if (!selectedBoard) {
      if (!silent) {
        setShowBoardWarning(true);
        setTimeout(() => setShowBoardWarning(false), 3000);
      }
      return;
    }
    setAnalysing(true);
    setStopping(false);
    if (!silent) setLastRunResult(null);
    try {
      const boardParam = selectedBoard !== 'All Boards' ? selectedBoard : null;
      const res = await qaClient.post('/live-qa/analyse', { board: boardParam });
      if (res.data?.status === 'already_running') {
        if (!silent) setLastRunResult({ status: 'info', message: 'Analysis is already running in the background. Results will appear automatically.' });
      } else {
        // Redis was cleared synchronously on the server before this response.
        // Clear local state immediately so the UI shows a clean slate, then
        // re-fetch to sync stats too.
        setTickets([]);
        await fetchData(true);
        if (!silent) setLastRunResult({ status: 'accepted', message: 'Analysis started. Tickets will update as they are processed.' });
      }
      // Poll for completion every 5s
      const pollStatus = setInterval(async () => {
        try {
          const statusRes = await qaClient.get('/live-qa/analyse/status');
          if (!statusRes.data.running) {
            clearInterval(pollStatus);
            setAnalysing(false);
            setStopping(false);
            const result = statusRes.data.last_result;
            if (result && !silent) setLastRunResult(result);
            await fetchData(true);
          } else {
            await fetchData(true); // show progressive results
          }
        } catch {
          clearInterval(pollStatus);
          setAnalysing(false);
          setStopping(false);
          autoRunRef.current = false;
        }
      }, 5000);
    } catch (err) {
      console.error('Live analysis failed:', err);
      if (!silent) setLastRunResult({ status: 'error', error: String(err) });
      setAnalysing(false);
      setStopping(false);
      autoRunRef.current = false;
    }
  };

  const stopAnalysis = async () => {
    if (!analysing || stopping) return;
    setStopping(true);
    try {
      await qaClient.post('/live-qa/analyse/stop');
      setLastRunResult({ status: 'info', message: 'Stop requested. Current ticket will finish, then analysis will halt.' });
    } catch (err) {
      console.error('Failed to stop analysis:', err);
      setStopping(false);
    }
  };

  const [ticketSearch, setTicketSearch] = useState('');

  // Filter tickets by selected category, then by ticket number search
  const filteredTickets = selectedCategory
    ? tickets.filter(t => (t.flags || []).some(f => f.category === selectedCategory))
    : tickets;

  const displayedTickets = ticketSearch.trim()
    ? filteredTickets.filter(t => String(t.ticket_id).includes(ticketSearch.trim()))
    : filteredTickets;

  const HEALTH_OPTIONS = [
    { value: null,       label: 'All Health',  dot: 'bg-white/40' },
    { value: 'critical', label: 'Critical',    dot: 'bg-red-500' },
    { value: 'at_risk',  label: 'At Risk',     dot: 'bg-amber-500' },
    { value: 'healthy',  label: 'Healthy',     dot: 'bg-green-500' },
  ];

  const FILTER_BOARD_OPTIONS = [
    { value: null,                       label: 'All Boards' },
    { value: 'MSP Business - Helpdesk',  label: 'MSP Business - Helpdesk' },
    { value: 'Support Team',             label: 'Support Team' },
  ];

  const headerActions = (
    <>
      <LivePulse />

      {/* Board selector — locked while analysis is running */}
      <div className="relative">
        <button
          onClick={() => !analysing && setBoardsOpen(o => !o)}
          className={`px-4 py-2 rounded-lg glass-panel text-sm font-semibold transition-colors flex items-center gap-1.5 ${
            analysing
              ? 'opacity-50 cursor-not-allowed'
              : selectedBoard
              ? 'text-brand'
              : 'text-text-secondary hover:text-text-primary'
          }`}
        >
          {selectedBoard ?? 'Select Board'}
          <svg className={`w-3.5 h-3.5 transition-transform ${boardsOpen ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
          </svg>
        </button>
        {boardsOpen && !analysing && (
          <div className="absolute left-0 mt-1 z-50 min-w-52 rounded-xl glass-panel border border-white/10 shadow-xl py-1">
            {BOARD_OPTIONS.map(opt => (
              <button
                key={opt}
                onClick={() => { setSelectedBoard(opt); setBoardsOpen(false); }}
                className={`w-full text-left px-4 py-2 text-sm hover:bg-white/10 ${selectedBoard === opt ? 'text-brand font-semibold' : 'text-text-secondary'}`}
              >{opt}</button>
            ))}
          </div>
        )}
      </div>

      <div className="relative">
        {showBoardWarning && (
          <div className="absolute bottom-full mb-2 left-1/2 -translate-x-1/2 whitespace-nowrap bg-amber-500 text-white text-xs font-semibold px-3 py-1.5 rounded-lg shadow-lg z-50 pointer-events-none">
            Select a board before initiating the audit
          </div>
        )}
        {analysing ? (
          <button onClick={stopAnalysis} disabled={stopping}
            className="px-4 py-2 rounded-lg bg-red-500/90 hover:bg-red-500 text-white text-sm font-semibold transition-colors flex items-center gap-2 disabled:opacity-60"
          >
            {stopping ? (
              <><span className="animate-spin inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full" /> Stopping...</>
            ) : (
              <><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M5.25 7.5A2.25 2.25 0 017.5 5.25h9a2.25 2.25 0 012.25 2.25v9a2.25 2.25 0 01-2.25 2.25h-9a2.25 2.25 0 01-2.25-2.25v-9z" /></svg> Stop Analysis</>
            )}
          </button>
        ) : (
          <button onClick={() => runAnalysis(false)}
            className="px-4 py-2 rounded-lg bg-brand/90 hover:bg-brand text-white text-sm font-semibold transition-colors flex items-center gap-2"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg> Run Live Analysis
          </button>
        )}
      </div>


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
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 mb-8">
            <KPICard
              label="Live Tickets" value={stats?.total_tickets ?? 0}
              valueColor="text-text-primary"
              active={!filterHealth}
              onClick={() => setFilterHealth(null)}
            />
            <KPICard
              label="Critical" value={stats?.critical_tickets ?? 0}
              valueColor="text-red-400" subtitle="immediate action"
              subtitleColor="text-red-400/60"
              active={filterHealth === 'critical'}
              onClick={() => setFilterHealth(filterHealth === 'critical' ? null : 'critical')}
              accentBorder={stats?.critical_tickets > 0 ? 'border-red-500/30' : undefined}
            />
            <KPICard
              label="At Risk" value={stats?.at_risk_tickets ?? 0}
              valueColor="text-amber-400" subtitle="needs attention"
              subtitleColor="text-amber-400/60"
              active={filterHealth === 'at_risk'}
              onClick={() => setFilterHealth(filterHealth === 'at_risk' ? null : 'at_risk')}
            />
            <KPICard
              label="Healthy" value={stats?.healthy_tickets ?? 0}
              valueColor="text-green-400" subtitle="on track"
              subtitleColor="text-green-400/60"
              active={filterHealth === 'healthy'}
              onClick={() => setFilterHealth(filterHealth === 'healthy' ? null : 'healthy')}
            />
            <KPICard
              label="Total Flags" value={stats?.total_flags ?? 0}
              valueColor="text-purple-400"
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

          {/* Filters row */}
          <div className="flex items-center gap-2 mb-6 flex-wrap">
            <span className="text-text-secondary text-xs font-semibold mr-1">Filter:</span>

            <FilterSelect
              value={filterHealth}
              onChange={setFilterHealth}
              options={HEALTH_OPTIONS}
            />

            <FilterSelect
              value={filterBoard}
              onChange={setFilterBoard}
              options={FILTER_BOARD_OPTIONS}
            />

            {selectedCategory && (
              <button
                onClick={() => setSelectedCategory(null)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-purple-500/15 text-purple-400 border border-purple-500/30 hover:bg-purple-500/25 transition-colors"
              >
                <CategoryIcon category={selectedCategory} className="w-3 h-3" />
                {CATEGORY_LABELS[selectedCategory] || selectedCategory}
                <span className="ml-1">&times;</span>
              </button>
            )}

            {(filterHealth || filterBoard || selectedCategory) && (
              <button
                onClick={() => { setFilterHealth(null); setFilterBoard(null); setSelectedCategory(null); }}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold glass-panel text-text-secondary hover:text-text-primary border border-white/10 hover:border-white/20 transition-colors"
              >
                <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
                Remove Filters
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

          {/* Ticket number search */}
          {tickets.length > 0 && (
            <div className="mb-4 relative max-w-xs">
              <svg className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-secondary/50 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
              </svg>
              <input
                type="text"
                inputMode="numeric"
                placeholder="Search by ticket #"
                value={ticketSearch}
                onChange={e => setTicketSearch(e.target.value.replace(/\D/g, ''))}
                className="w-full pl-9 pr-8 py-2 rounded-lg glass-panel text-sm text-text-primary placeholder:text-text-secondary/40 border border-white/10 focus:border-white/25 focus:outline-none bg-transparent"
              />
              {ticketSearch && (
                <button
                  onClick={() => setTicketSearch('')}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-text-secondary hover:text-text-primary transition-colors"
                >
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              )}
            </div>
          )}

          {/* Ticket Cards */}
          {displayedTickets.length === 0 ? (
            <div className="glass-panel p-16 text-center">
              <div className="flex justify-center mb-4">
                {analysing ? (
                  <span className="animate-spin inline-block w-12 h-12 border-4 border-brand/30 border-t-brand rounded-full" />
                ) : (
                  <svg className="w-12 h-12 text-text-secondary/40" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
                  </svg>
                )}
              </div>
              {ticketSearch ? (
                <>
                  <p className="text-text-primary text-lg font-semibold mb-2">No ticket matching #{ticketSearch}</p>
                  <p className="text-text-secondary text-sm mb-6">Ticket not found in the current analysed list.</p>
                  <button onClick={() => setTicketSearch('')} className="px-6 py-3 rounded-xl glass-panel text-text-primary font-semibold transition-colors hover:bg-white/10">Clear Search</button>
                </>
              ) : selectedCategory ? (
                <>
                  <p className="text-text-primary text-lg font-semibold mb-2">No tickets with {CATEGORY_LABELS[selectedCategory] || selectedCategory} flags</p>
                  <p className="text-text-secondary text-sm mb-6">Try clearing the category filter to see all tickets.</p>
                  <button onClick={() => setSelectedCategory(null)} className="px-6 py-3 rounded-xl glass-panel text-text-primary font-semibold transition-colors hover:bg-white/10">Clear Filter</button>
                </>
              ) : analysing ? (
                <>
                  <p className="text-text-primary text-lg font-semibold mb-2">Scanning open tickets…</p>
                  <p className="text-text-secondary text-sm">Fetching and analysing tickets from HaloPSA. This takes 1–2 minutes.</p>
                </>
              ) : (
                <>
                  <p className="text-text-primary text-lg font-semibold mb-2">No live tickets analysed yet</p>
                  <p className="text-text-secondary text-sm mb-6">
                    {selectedBoard
                      ? 'Click "Run Live Analysis" to scan open tickets on the selected board.'
                      : 'Select a board from the dropdown above, then click "Run Live Analysis" to begin.'
                    }
                  </p>
                  {selectedBoard && (
                    <button onClick={() => runAnalysis(false)} disabled={analysing}
                      className="px-6 py-3 rounded-xl bg-brand/90 hover:bg-brand text-white font-semibold transition-colors"
                    >Run Live Analysis</button>
                  )}
                </>
              )}
            </div>
          ) : (
            <div className="space-y-3">
              {displayedTickets.map(ticket => {
                const isExpanded = expandedTicket === ticket.ticket_id;
                const flags = ticket.flags || [];
                const criticalFlags = flags.filter(f => f.severity === 'critical');
                const warningFlags = flags.filter(f => f.severity === 'warning');
                const infoFlags = flags.filter(f => f.severity === 'info');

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
                              breached={!ticket.exclude_from_sla && new Date(ticket.sla_respond_by) < new Date()}
                              excluded={ticket.exclude_from_sla}
                            />
                          )}
                          {ticket.sla_fix_by && (
                            <SLAField
                              label="Fix by"
                              value={new Date(ticket.sla_fix_by).toLocaleString()}
                              breached={!ticket.exclude_from_sla && new Date(ticket.sla_fix_by) < new Date()}
                              excluded={ticket.exclude_from_sla}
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
                                {flag.category === 'upsell_opportunity' && flag.evidence && (
                                  <p className="text-[11px] text-text-secondary/60 mt-1.5 ml-6 italic">
                                    Evidence: {flag.evidence}
                                  </p>
                                )}
                                {flag.field_reference && (
                                  <p className="text-[10px] text-text-secondary/50 mt-1.5 ml-6 font-mono">
                                    Field reference: {flag.field_reference}
                                  </p>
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

          {/* Footer — auto-refresh indicator */}
          <div className="mt-8 text-center">
            <p className="text-[10px] text-text-secondary/50">
              Auto-refreshing every {POLL_INTERVAL / 1000}s &middot; {displayedTickets.length} ticket{displayedTickets.length !== 1 ? 's' : ''} shown
              {ticketSearch && ` \u2014 searching #${ticketSearch}`}
              {selectedCategory && !ticketSearch && ` \u2014 filtered by ${CATEGORY_LABELS[selectedCategory] || selectedCategory}`}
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

function SLAField({ label, value, breached = false, excluded = false }) {
  return (
    <span className={breached ? 'text-red-400' : 'text-text-secondary'}>
      {label}: <span className="font-medium">{value}</span>
      {breached && (
        <span className="ml-1.5 text-[10px] font-bold uppercase bg-red-500/20 text-red-400 px-1.5 py-0.5 rounded">Breached</span>
      )}
      {excluded && (
        <span className="ml-1.5 text-[10px] font-bold uppercase bg-white/10 text-text-secondary/60 px-1.5 py-0.5 rounded">SLA Excluded</span>
      )}
    </span>
  );
}

function FilterSelect({ value, onChange, options }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    function handle(e) {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    }
    document.addEventListener('mousedown', handle);
    return () => document.removeEventListener('mousedown', handle);
  }, []);

  const selected = options.find(o => o.value === value) ?? options[0];

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen(o => !o)}
        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg glass-panel text-xs font-semibold border transition-colors ${
          value ? 'text-brand border-brand/30' : 'text-text-secondary border-white/10 hover:text-text-primary'
        }`}
      >
        {selected.dot && <span className={`w-1.5 h-1.5 rounded-full ${selected.dot}`} />}
        {selected.label}
        <svg className={`w-3 h-3 transition-transform ${open ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      {open && (
        <div className="absolute left-0 mt-1 z-50 min-w-max rounded-xl glass-panel border border-white/10 shadow-xl py-1">
          {options.map(opt => (
            <button
              key={String(opt.value)}
              onClick={() => { onChange(opt.value); setOpen(false); }}
              className={`w-full text-left px-4 py-2 text-xs flex items-center gap-2 hover:bg-white/10 transition-colors ${value === opt.value ? 'text-brand font-semibold' : 'text-text-secondary'}`}
            >
              {opt.dot && <span className={`w-1.5 h-1.5 rounded-full ${opt.dot}`} />}
              {opt.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
