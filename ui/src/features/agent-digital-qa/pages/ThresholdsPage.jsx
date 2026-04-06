import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

const TRIGGER_LABELS = {
  streak:           { label: 'Streak',         color: 'bg-red-500/20 text-red-400 border-red-500/30' },
  volume:           { label: 'Volume',         color: 'bg-orange-500/20 text-orange-400 border-orange-500/30' },
  average:          { label: 'Avg Score',      color: 'bg-amber-500/20 text-amber-400 border-amber-500/30' },
  bottom_performer: { label: 'Bottom Perf.',   color: 'bg-pink-500/20 text-pink-400 border-pink-500/30' },
  client_quality:   { label: 'Client Quality', color: 'bg-rose-500/20 text-rose-400 border-rose-500/30' },
};

function AlertTypeBadge({ type, triggerType, method }) {
  if (type === 'coaching') {
    const t = TRIGGER_LABELS[triggerType] || TRIGGER_LABELS.streak;
    return (
      <span className={`px-2 py-0.5 rounded text-xs font-semibold border ${t.color}`}>
        Coaching · {t.label}
      </span>
    );
  }
  const methodLabel = method === 'category' ? 'Pattern' : method === 'ai_prompt' ? 'AI Prompt' : 'AI Recs';
  return (
    <span className="px-2 py-0.5 rounded text-xs font-semibold bg-purple-500/20 text-purple-400 border border-purple-500/30">
      Upsell · {methodLabel}
    </span>
  );
}

function ScoreBadge({ pct }) {
  const color = pct >= 75 ? 'text-green-400' : pct >= 60 ? 'text-blue-400' : pct >= 40 ? 'text-amber-400' : 'text-red-400';
  return <span className={`font-bold ${color}`}>{pct}%</span>;
}

function TicketDetailTable({ tickets, type }) {
  if (!tickets || tickets.length === 0) return null;

  if (type === 'coaching') {
    return (
      <div className="mt-4 border-t border-white/10 pt-4">
        <p className="text-xs text-text-secondary font-semibold mb-2 uppercase tracking-wide">Flagged Tickets</p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-text-secondary border-b border-white/10">
                <th className="py-2 pr-3 text-left font-medium">Ticket</th>
                <th className="py-2 pr-3 text-left font-medium">Title</th>
                <th className="py-2 pr-3 text-left font-medium">Client</th>
                <th className="py-2 pr-3 text-center font-medium">Score</th>
                <th className="py-2 pr-3 text-left font-medium">Date</th>
              </tr>
            </thead>
            <tbody>
              {tickets.map((t, i) => (
                <tr key={i} className="border-b border-white/5 hover:bg-white/[0.02]">
                  <td className="py-2 pr-3 font-mono text-text-secondary">#{t.ticket_id}</td>
                  <td className="py-2 pr-3 text-text-primary max-w-[260px] truncate">{t.title || '—'}</td>
                  <td className="py-2 pr-3 text-text-secondary">{t.client_name || '—'}</td>
                  <td className="py-2 pr-3 text-center"><ScoreBadge pct={t.percentage ?? 0} /></td>
                  <td className="py-2 pr-3 text-text-secondary">{t.date || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {/* Show recommendations from first ticket if available */}
        {tickets[0]?.recommendations?.length > 0 && (
          <div className="mt-3 p-3 rounded-lg bg-white/[0.03] border border-white/5">
            <p className="text-xs text-text-secondary font-semibold mb-1">Top Recommendations</p>
            <ul className="space-y-1 text-xs text-text-secondary list-disc list-inside">
              {tickets.slice(0, 3).flatMap(t => t.recommendations || []).slice(0, 5).map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    );
  }

  // Upsell type
  return (
    <div className="mt-4 border-t border-white/10 pt-4">
      <p className="text-xs text-text-secondary font-semibold mb-2 uppercase tracking-wide">Evidence Tickets</p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs text-text-secondary border-b border-white/10">
              <th className="py-2 pr-3 text-left font-medium">Ticket</th>
              <th className="py-2 pr-3 text-left font-medium">Title</th>
              <th className="py-2 pr-3 text-left font-medium">Category</th>
              <th className="py-2 pr-3 text-center font-medium">Score</th>
              <th className="py-2 pr-3 text-left font-medium">Date</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((t, i) => (
              <tr key={i} className="border-b border-white/5 hover:bg-white/[0.02]">
                <td className="py-2 pr-3 font-mono text-text-secondary">#{t.ticket_id}</td>
                <td className="py-2 pr-3 text-text-primary max-w-[260px] truncate">{t.title || '—'}</td>
                <td className="py-2 pr-3 text-text-secondary">{t.category || '—'}</td>
                <td className="py-2 pr-3 text-center"><ScoreBadge pct={t.pct ?? 0} /></td>
                <td className="py-2 pr-3 text-text-secondary">{t.date || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {/* Show AI reasoning if available */}
      {tickets.some(t => t.ai_reasoning) && (
        <div className="mt-3 p-3 rounded-lg bg-purple-500/5 border border-purple-500/20">
          <p className="text-xs text-purple-400 font-semibold mb-1">AI Reasoning</p>
          <ul className="space-y-1 text-xs text-text-secondary list-disc list-inside">
            {tickets.filter(t => t.ai_reasoning).map((t, i) => (
              <li key={i}>{t.ai_reasoning}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export default function ThresholdsPage() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState(null);
  const [resetting, setResetting] = useState(false);
  const [resetResult, setResetResult] = useState(null);
  const [recalibrating, setRecalibrating] = useState(false);
  const [recalibResult, setRecalibResult] = useState(null);
  const [filter, setFilter] = useState('all'); // 'all' | 'coaching' | 'upsell'
  const [expandedIds, setExpandedIds] = useState(new Set());

  const fetchAlerts = () => {
    setLoading(true);
    qaClient.get('/thresholds/alerts')
      .then(res => setData(res.data))
      .catch(err => console.error('Failed to load alerts:', err))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchAlerts(); }, []);

  const toggleExpanded = (id) => {
    setExpandedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleRunAnalysis = async () => {
    setRunning(true);
    setRunResult(null);
    try {
      const res = await qaClient.post('/thresholds/run');
      if (res.data?.status === 'already_running') {
        setRunResult({ status: 'info', message: 'Analysis is already running in the background.', progress: res.data.progress || 'Processing...' });
        // Still start polling to track progress
        startPolling();
      } else if (res.data?.status === 'accepted') {
        setRunResult({ status: 'info', message: 'Analysis started. This may take a few minutes...', progress: 'Starting...' });
        startPolling();
      } else {
        // Legacy: direct result
        setRunResult(res.data);
        fetchAlerts();
        setRunning(false);
      }
    } catch (err) {
      setRunResult({ error: err?.response?.data?.detail ?? 'Run failed' });
      setRunning(false);
    }
  };

  const startPolling = () => {
    const startTime = Date.now();
    const MAX_POLL_TIME = 5 * 60 * 1000; // 5 minutes max
    
    const pollStatus = setInterval(async () => {
      try {
        // Timeout protection
        if (Date.now() - startTime > MAX_POLL_TIME) {
          clearInterval(pollStatus);
          setRunning(false);
          setRunResult({ status: 'timeout', message: 'Analysis is taking too long. It may still be running in the background. Refresh the page to check results.' });
          fetchAlerts();
          return;
        }

        const statusRes = await qaClient.get('/thresholds/status');
        const { running: isRunning, progress, last_result } = statusRes.data;
        
        // Update progress in real-time
        if (isRunning && progress) {
          setRunResult(prev => ({ ...prev, progress }));
        }
        
        if (!isRunning) {
          clearInterval(pollStatus);
          setRunning(false);
          if (last_result) {
            setRunResult(last_result);
          }
          fetchAlerts();
        }
      } catch (err) {
        clearInterval(pollStatus);
        setRunning(false);
        setRunResult({ error: 'Failed to check analysis status. Please refresh.' });
      }
    }, 2000); // Poll every 2 seconds for better responsiveness
  };

  const handleReset = async () => {
    if (!window.confirm('This will delete all HaloPSA tickets created by threshold analysis and clear local records. Continue?')) return;
    setResetting(true);
    setResetResult(null);
    try {
      const res = await qaClient.post('/thresholds/reset');
      setResetResult(res.data);
      fetchAlerts();
    } catch (err) {
      setResetResult({ error: err?.response?.data?.detail ?? 'Reset failed' });
    } finally {
      setResetting(false);
    }
  };

  const handleRecalibrate = async () => {
    setRecalibrating(true);
    setRecalibResult(null);
    try {
      const res = await qaClient.post('/thresholds/recalibrate');
      setRecalibResult(res.data);
    } catch (err) {
      setRecalibResult({ error: err?.response?.data?.detail ?? 'Recalibration failed' });
    } finally {
      setRecalibrating(false);
    }
  };

  const filtered = (data?.alerts ?? []).filter(a => filter === 'all' || a.type === filter);

  return (
    <div className="p-8 pb-20 max-w-6xl mx-auto">

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
        <div>
          <button
            onClick={() => navigate(-1)}
            className="text-text-secondary text-sm hover:text-text-primary transition-colors mb-1"
          >
            ← Back
          </button>
          <h1 className="text-3xl font-black tracking-tight text-text-primary">Threshold Alerts</h1>
          <p className="text-text-secondary mt-1">Coaching and upsell opportunities raised as HaloPSA tickets</p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={handleRecalibrate}
            disabled={recalibrating}
            className="px-4 py-2 rounded-lg bg-blue-600/20 hover:bg-blue-600/30 disabled:opacity-50 text-blue-400 text-sm font-semibold transition-colors border border-blue-500/30 shrink-0"
          >
            {recalibrating ? 'Recalibrating…' : 'Recalibrate Scores'}
          </button>
          <button
            onClick={handleReset}
            disabled={resetting}
            className="px-4 py-2 rounded-lg bg-red-600/20 hover:bg-red-600/30 disabled:opacity-50 text-red-400 text-sm font-semibold transition-colors border border-red-500/30 shrink-0"
          >
            {resetting ? 'Resetting…' : 'Reset Alerts'}
          </button>
          <button
            onClick={handleRunAnalysis}
            disabled={running}
            className="px-5 py-2.5 rounded-lg bg-purple-600 hover:bg-purple-500 disabled:opacity-50 text-white text-sm font-semibold transition-colors shrink-0"
          >
            {running ? 'Running…' : 'Run Threshold Analysis'}
          </button>
        </div>
      </div>

      {/* Run progress/result banner */}
      {running && runResult?.progress && (
        <div className="glass-panel p-4 mb-6 border border-blue-500/30 bg-blue-500/5">
          <div className="flex items-center gap-3">
            <div className="w-5 h-5 border-2 border-blue-400 border-t-transparent rounded-full animate-spin" />
            <div>
              <p className="text-blue-400 text-sm font-semibold">Analysis in progress...</p>
              <p className="text-text-secondary text-sm mt-1">{runResult.progress}</p>
            </div>
          </div>
        </div>
      )}
      {runResult && !runResult.error && !running && runResult.total_new_alerts !== undefined && (
        <div className="glass-panel p-4 mb-6 border border-green-500/30 bg-green-500/5">
          <p className="text-green-400 text-sm font-semibold">Analysis complete</p>
          <p className="text-text-secondary text-sm mt-1">
            {runResult.total_new_alerts === 0
              ? 'No new thresholds triggered — all audits are up to date.'
              : `${runResult.coaching_alerts_created} coaching alert${runResult.coaching_alerts_created !== 1 ? 's' : ''} · ${runResult.upsell_alerts_created} upsell alert${runResult.upsell_alerts_created !== 1 ? 's' : ''} created in HaloPSA.`}
          </p>
          {runResult.errors?.length > 0 && (
            <p className="text-amber-400 text-xs mt-2">{runResult.errors.length} error(s) — check logs.</p>
          )}
        </div>
      )}
      {runResult?.status === 'timeout' && (
        <div className="glass-panel p-4 mb-6 border border-amber-500/30 bg-amber-500/5">
          <p className="text-amber-400 text-sm font-semibold">Analysis timeout</p>
          <p className="text-text-secondary text-sm mt-1">{runResult.message}</p>
        </div>
      )}
      {runResult?.error && (
        <div className="glass-panel p-4 mb-6 border border-red-500/30 bg-red-500/5">
          <p className="text-red-400 text-sm font-semibold">Run failed: {runResult.error}</p>
        </div>
      )}

      {/* Reset result banner */}
      {resetResult && !resetResult.error && (
        <div className="glass-panel p-4 mb-6 border border-blue-500/30 bg-blue-500/5">
          <p className="text-blue-400 text-sm font-semibold">Alerts reset</p>
          <p className="text-text-secondary text-sm mt-1">
            {resetResult.deleted_from_halopsa} ticket{resetResult.deleted_from_halopsa !== 1 ? 's' : ''} deleted from HaloPSA · local records cleared.
            {resetResult.failed > 0 && ` (${resetResult.failed} deletion error${resetResult.failed !== 1 ? 's' : ''})`}
          </p>
        </div>
      )}
      {resetResult?.error && (
        <div className="glass-panel p-4 mb-6 border border-red-500/30 bg-red-500/5">
          <p className="text-red-400 text-sm font-semibold">Reset failed: {resetResult.error}</p>
        </div>
      )}

      {/* Recalibrate result banner */}
      {recalibResult && !recalibResult.error && (
        <div className="glass-panel p-4 mb-6 border border-blue-500/30 bg-blue-500/5">
          <p className="text-blue-400 text-sm font-semibold">Score recalibration complete</p>
          <p className="text-text-secondary text-sm mt-1">
            {recalibResult.audits_recalibrated} of {recalibResult.total_audits} audits updated · new average: <span className="text-text-primary font-semibold">{recalibResult.new_average_percentage}%</span>
          </p>
        </div>
      )}
      {recalibResult?.error && (
        <div className="glass-panel p-4 mb-6 border border-red-500/30 bg-red-500/5">
          <p className="text-red-400 text-sm font-semibold">Recalibration failed: {recalibResult.error}</p>
        </div>
      )}

      {/* Summary KPIs */}
      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="glass-panel p-5">
          <p className="text-text-secondary text-sm mb-1">Total Alerts</p>
          <p className="text-3xl font-black text-text-primary">{data?.total ?? 0}</p>
        </div>
        <div className="glass-panel p-5 cursor-pointer" onClick={() => setFilter(f => f === 'coaching' ? 'all' : 'coaching')}>
          <p className="text-text-secondary text-sm mb-1">Coaching Alerts</p>
          <p className="text-3xl font-black text-amber-400">{data?.coaching_count ?? 0}</p>
          {filter === 'coaching' && <p className="text-xs text-amber-400 mt-1">Filtered ↑</p>}
        </div>
        <div className="glass-panel p-5 cursor-pointer" onClick={() => setFilter(f => f === 'upsell' ? 'all' : 'upsell')}>
          <p className="text-text-secondary text-sm mb-1">Upsell Alerts</p>
          <p className="text-3xl font-black text-purple-400">{data?.upsell_count ?? 0}</p>
          {filter === 'upsell' && <p className="text-xs text-purple-400 mt-1">Filtered ↑</p>}
        </div>
      </div>

      {/* Filter tabs */}
      <div className="flex gap-2 mb-4">
        {['all', 'coaching', 'upsell'].map(f => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-3 py-1.5 rounded-lg text-sm font-semibold transition-colors capitalize ${
              filter === f
                ? 'bg-white/10 text-text-primary'
                : 'text-text-secondary hover:text-text-primary'
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      {/* Alerts list */}
      {loading ? (
        <div className="flex items-center justify-center h-40">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand" />
        </div>
      ) : filtered.length === 0 ? (
        <div className="glass-panel p-10 text-center">
          <p className="text-text-secondary">
            {data?.total === 0
              ? 'No alerts yet. Click "Run Threshold Analysis" to scan audits.'
              : 'No alerts match the current filter.'}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map(alert => {
            const isExpanded = expandedIds.has(alert.id);
            const hasDetail = (alert.tickets_detail && alert.tickets_detail.length > 0) || (alert.ticket_ids && alert.ticket_ids.length > 0);
            return (
              <div key={alert.id} className="glass-panel p-5">
                <div
                  className={`flex items-start gap-3 ${hasDetail ? 'cursor-pointer' : ''}`}
                  onClick={() => hasDetail && toggleExpanded(alert.id)}
                >
                  {/* Expand chevron */}
                  {hasDetail && (
                    <button className="mt-0.5 text-text-secondary hover:text-text-primary transition-colors shrink-0">
                      <svg className={`w-4 h-4 transition-transform duration-200 ${isExpanded ? 'rotate-90' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
                      </svg>
                    </button>
                  )}
                  <AlertTypeBadge type={alert.type} triggerType={alert.trigger_type} method={alert.method} />
                  <div className="flex-1 min-w-0">
                    <p className="text-text-primary text-sm font-semibold">{alert.summary}</p>

                    <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs text-text-secondary">
                      {alert.type === 'coaching' && (
                        <>
                          <span>Engineer: <span className="text-text-primary">{alert.agent_name}</span></span>
                          <span>Streak: <span className="text-amber-400 font-semibold">{alert.streak_length} tickets</span></span>
                          <span>Score range: <span className="text-text-primary">{alert.score_range?.min?.toFixed(1)}% – {alert.score_range?.max?.toFixed(1)}%</span></span>
                        </>
                      )}

                      {alert.type === 'upsell' && (
                        <>
                          <span>Client: <span className="text-text-primary">{alert.client_name}</span></span>
                          <span>Opportunity: <span className="text-purple-400 font-semibold">{alert.opportunity}</span></span>
                          <span>Evidence tickets: <span className="text-text-primary">{alert.ticket_count}</span></span>
                        </>
                      )}

                      {alert.halo_ticket_ref && (
                        <span>HaloPSA Ref: <span className="text-brand font-semibold">{alert.halo_ticket_ref}</span></span>
                      )}
                      <span>Created: {new Date(alert.created_at).toLocaleDateString()}</span>
                    </div>

                    {/* Collapsed ticket IDs preview */}
                    {!isExpanded && alert.ticket_ids?.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {alert.ticket_ids.slice(0, 6).map(tid => (
                          <span key={tid} className="px-2 py-0.5 rounded bg-white/5 text-xs text-text-secondary">
                            #{tid}
                          </span>
                        ))}
                        {alert.ticket_ids.length > 6 && (
                          <span className="px-2 py-0.5 rounded bg-white/5 text-xs text-text-secondary">
                            +{alert.ticket_ids.length - 6} more
                          </span>
                        )}
                      </div>
                    )}

                    {/* AI summary for upsell */}
                    {!isExpanded && alert.ai_summary && (
                      <p className="mt-2 text-xs text-purple-300/80 italic">
                        {alert.ai_summary.length > 120 ? alert.ai_summary.slice(0, 120) + '…' : alert.ai_summary}
                      </p>
                    )}
                  </div>
                </div>

                {/* Expanded detail section */}
                {isExpanded && (
                  <>
                    {alert.ai_summary && (
                      <div className="mt-3 p-3 rounded-lg bg-purple-500/5 border border-purple-500/20">
                        <p className="text-xs text-purple-400 font-semibold mb-1">AI Summary</p>
                        <p className="text-sm text-text-secondary">{alert.ai_summary}</p>
                      </div>
                    )}
                    <TicketDetailTable
                      tickets={alert.tickets_detail}
                      type={alert.type}
                    />
                    {/* Fallback: show ticket IDs if no detail */}
                    {(!alert.tickets_detail || alert.tickets_detail.length === 0) && alert.ticket_ids?.length > 0 && (
                      <div className="mt-4 border-t border-white/10 pt-4">
                        <p className="text-xs text-text-secondary font-semibold mb-2 uppercase tracking-wide">Ticket IDs</p>
                        <div className="flex flex-wrap gap-1.5">
                          {alert.ticket_ids.map(tid => (
                            <span key={tid} className="px-2 py-0.5 rounded bg-white/5 text-xs text-text-secondary font-mono">
                              #{tid}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
