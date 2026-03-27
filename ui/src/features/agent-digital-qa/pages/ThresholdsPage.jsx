import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

const TRIGGER_LABELS = {
  streak:  { label: 'Streak',   color: 'bg-red-500/20 text-red-400 border-red-500/30' },
  volume:  { label: 'Volume',   color: 'bg-orange-500/20 text-orange-400 border-orange-500/30' },
  average: { label: 'Avg Score', color: 'bg-amber-500/20 text-amber-400 border-amber-500/30' },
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
  return (
    <span className="px-2 py-0.5 rounded text-xs font-semibold bg-purple-500/20 text-purple-400 border border-purple-500/30">
      Upsell · {method === 'category' ? 'Pattern' : 'AI Recs'}
    </span>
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

  const fetchAlerts = () => {
    setLoading(true);
    qaClient.get('/thresholds/alerts')
      .then(res => setData(res.data))
      .catch(err => console.error('Failed to load alerts:', err))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchAlerts(); }, []);

  const handleRunAnalysis = async () => {
    setRunning(true);
    setRunResult(null);
    try {
      const res = await qaClient.post('/thresholds/run');
      setRunResult(res.data);
      fetchAlerts();
    } catch (err) {
      setRunResult({ error: err?.response?.data?.detail ?? 'Run failed' });
    } finally {
      setRunning(false);
    }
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
            onClick={() => navigate('/agents/agent-digital-qa')}
            className="text-text-secondary text-sm hover:text-text-primary transition-colors mb-1"
          >
            ← Dashboard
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

      {/* Run result banner */}
      {runResult && !runResult.error && (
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
          {filtered.map(alert => (
            <div key={alert.id} className="glass-panel p-5">
              <div className="flex items-start gap-3">
                <AlertTypeBadge type={alert.type} triggerType={alert.trigger_type} method={alert.method} />
                <div className="flex-1 min-w-0">
                  <p className="text-text-primary text-sm font-semibold">{alert.summary}</p>

                  <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs text-text-secondary">
                    <span>Engineer: <span className="text-text-primary">{alert.agent_name}</span></span>

                    {alert.type === 'coaching' && (
                      <>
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

                  {alert.type === 'coaching' && alert.ticket_ids?.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {alert.ticket_ids.map(tid => (
                        <span key={tid} className="px-2 py-0.5 rounded bg-white/5 text-xs text-text-secondary">
                          #{tid}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
