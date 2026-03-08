import { useParams, useSearchParams } from 'react-router-dom';
import { Play, RefreshCw, BarChart2, AlertTriangle, CheckCircle, XCircle, Loader2, ClipboardList, TrendingUp, Hash } from 'lucide-react';
import DateRangePicker from '../components/ui/DateRangePicker';
import { useState, useEffect, useCallback } from 'react';
import { createAgentClient } from '@/lib/apiClient';

const analyzerClient = createAgentClient('agent-client-analyzer');

// ─── Status helpers ──────────────────────────────────────────────────────────

const STATUS_CONFIG = {
  ok:       { color: 'text-emerald-400', bg: 'bg-emerald-500/10', border: 'border-emerald-500/20', icon: CheckCircle },
  warning:  { color: 'text-amber-400',   bg: 'bg-amber-500/10',   border: 'border-amber-500/20',   icon: AlertTriangle },
  critical: { color: 'text-red-400',     bg: 'bg-red-500/10',     border: 'border-red-500/20',     icon: XCircle },
  error:    { color: 'text-red-400',     bg: 'bg-red-500/10',     border: 'border-red-500/20',     icon: XCircle },
  no_data:  { color: 'text-text-muted',  bg: 'bg-white/5',        border: 'border-glass-border',   icon: ClipboardList },
};

const MODE_CONFIG = {
  tool:    { label: 'Tool',    color: 'text-sky-400',    bg: 'bg-sky-500/10',    border: 'border-sky-500/20' },
  derived: { label: 'Derived', color: 'text-purple-400', bg: 'bg-purple-500/10', border: 'border-purple-500/20' },
};

const OUTPUT_ICON = {
  scalar:      Hash,
  categorical: BarChart2,
  timeseries:  TrendingUp,
};

function StatusBadge({ status }) {
  const cfg = STATUS_CONFIG[status] ?? STATUS_CONFIG.no_data;
  const Icon = cfg.icon;
  return (
    <span className={`inline-flex items-center gap-1.5 text-[11px] font-medium px-2 py-1 rounded-full border ${cfg.color} ${cfg.bg} ${cfg.border}`}>
      <Icon size={11} />
      {status?.replace('_', ' ') ?? 'unknown'}
    </span>
  );
}

function ModeBadge({ mode }) {
  const cfg = MODE_CONFIG[mode] ?? MODE_CONFIG.tool;
  return (
    <span className={`inline-flex items-center gap-1 text-[11px] font-medium px-2 py-1 rounded-full border ${cfg.color} ${cfg.bg} ${cfg.border}`}>
      {cfg.label}
    </span>
  );
}

// ─── Individual metric result cards ──────────────────────────────────────────

function ScalarCard({ result }) {
  const val = result.resolved_value;
  return (
    <div className="flex items-end gap-2 mt-3">
      <span className="text-4xl font-bold text-text-primary tabular-nums">
        {val !== null && val !== undefined ? Number(val).toLocaleString(undefined, { maximumFractionDigits: 2 }) : '—'}
      </span>
      {result.metric_unit && (
        <span className="text-sm text-text-muted mb-1">{result.metric_unit}</span>
      )}
    </div>
  );
}

function CategoricalCard({ result }) {
  const rows = result.resolved_payload;
  if (!Array.isArray(rows) || rows.length === 0) {
    return <p className="text-sm text-text-muted mt-3">No data returned.</p>;
  }

  const total = rows.reduce((s, r) => s + (Number(r.value) || 0), 0);

  return (
    <div className="mt-3 space-y-2">
      {rows.map((row, i) => {
        const pct = total > 0 ? (Number(row.value) / total) * 100 : 0;
        return (
          <div key={i}>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-text-secondary truncate max-w-[60%]">{String(row.key ?? '—')}</span>
              <span className="text-text-primary font-medium tabular-nums">
                {Number(row.value ?? 0).toLocaleString()} <span className="text-text-muted">({pct.toFixed(1)}%)</span>
              </span>
            </div>
            <div className="h-1.5 rounded-full bg-white/5 overflow-hidden">
              <div
                className="h-full rounded-full bg-brand transition-all duration-700"
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function TimeseriesCard({ result }) {
  const rows = result.resolved_payload;
  if (!Array.isArray(rows) || rows.length === 0) {
    return <p className="text-sm text-text-muted mt-3">No data returned.</p>;
  }

  const values = rows.map(r => Number(r.value) || 0);
  const max = Math.max(...values, 1);

  return (
    <div className="mt-3">
      <div className="flex items-end gap-0.5 h-16">
        {rows.map((row, i) => {
          const h = Math.max(4, (Number(row.value) / max) * 64);
          return (
            <div key={i} className="flex-1 flex flex-col justify-end group relative" title={`${row.date}: ${row.value}`}>
              <div
                className="rounded-sm bg-brand/60 group-hover:bg-brand transition-all duration-150"
                style={{ height: `${h}px` }}
              />
              {/* Tooltip on hover */}
              <div className="absolute bottom-full mb-1 left-1/2 -translate-x-1/2 hidden group-hover:block z-10
                              bg-background-secondary border border-glass-border rounded px-2 py-1 text-[10px] text-text-primary whitespace-nowrap shadow-lg">
                {row.date}<br />{Number(row.value).toLocaleString()}
              </div>
            </div>
          );
        })}
      </div>
      <div className="flex justify-between text-[10px] text-text-muted mt-1">
        <span>{rows[0]?.date ?? ''}</span>
        <span>{rows[rows.length - 1]?.date ?? ''}</span>
      </div>
    </div>
  );
}

function ErrorCard({ result }) {
  return (
    <div className="mt-3 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-300 flex items-start gap-2">
      <AlertTriangle size={15} className="mt-0.5 shrink-0" />
      <span className="font-mono text-xs leading-relaxed">{result.error ?? 'Unknown error'}</span>
    </div>
  );
}

function MetricResultCard({ result }) {
  const OutputIcon = OUTPUT_ICON[result.output_type] ?? Hash;
  const statusCfg = STATUS_CONFIG[result.status] ?? STATUS_CONFIG.no_data;

  const isError  = result.status === 'error';
  const isNoData = result.status === 'no_data';

  return (
    <div className={`glass-panel p-5 border ${statusCfg.border} flex flex-col`}>
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2 min-w-0">
          <OutputIcon size={14} className="text-text-muted shrink-0 mt-0.5" />
          <h3 className="text-sm font-semibold text-text-primary truncate">{result.metric_name}</h3>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <ModeBadge mode={result.mode} />
          <StatusBadge status={result.status} />
        </div>
      </div>

      <p className="text-[11px] text-text-muted mt-1 font-mono">{result.metric_slug}</p>

      {/* Body */}
      {isError && <ErrorCard result={result} />}
      {isNoData && !isError && <p className="text-sm text-text-muted mt-3">No data available for this period.</p>}

      {!isError && !isNoData && (
        <>
          {result.output_type === 'scalar'      && <ScalarCard      result={result} />}
          {result.output_type === 'categorical'  && <CategoricalCard result={result} />}
          {result.output_type === 'timeseries'   && <TimeseriesCard  result={result} />}
        </>
      )}
    </div>
  );
}

// ─── Empty state (no run yet) ─────────────────────────────────────────────────

function FirstRunPrompt({ dateRange, setDateRange, onRun, running }) {
  const ready = dateRange.from && dateRange.to;
  return (
    <div className="flex flex-col items-center justify-center py-24 gap-6">
      <div className="w-16 h-16 rounded-2xl bg-brand/10 border border-brand/20 flex items-center justify-center">
        <ClipboardList size={28} className="text-brand" />
      </div>
      <div className="text-center">
        <h3 className="text-xl font-semibold text-text-primary">No reports yet</h3>
        <p className="text-text-secondary mt-2 max-w-sm">
          Select a date range and run the first report for this client. Results will be saved and shown here.
        </p>
      </div>
      <div className="flex flex-col items-center gap-3">
        <DateRangePicker from={dateRange.from} to={dateRange.to} onChange={setDateRange} />
        <button
          className="btn btn-primary px-8 py-3 text-base shadow-lg disabled:opacity-50"
          onClick={onRun}
          disabled={!ready || running}
        >
          {running
            ? <><Loader2 size={18} className="animate-spin" /> Running…</>
            : <><Play size={18} /> Run First Report</>
          }
        </button>
      </div>
    </div>
  );
}

// ─── Run meta bar ─────────────────────────────────────────────────────────────

function RunMetaBar({ run }) {
  if (!run) return null;
  const okCount   = run.results?.filter(r => r.status === 'ok').length ?? 0;
  const errCount  = run.results?.filter(r => r.status === 'error').length ?? 0;
  const warnCount = run.results?.filter(r => r.status === 'warning' || r.status === 'critical').length ?? 0;

  return (
    <div className="flex flex-wrap items-center gap-4 text-sm text-text-secondary mb-6 pb-4 border-b border-glass-border">
      <span>
        Run ID: <code className="text-text-primary font-mono text-xs">{run.run_id}</code>
      </span>
      <span>
        Period:{' '}
        <span className="text-text-primary">
          {run.period?.start_date} → {run.period?.end_date}
        </span>
      </span>
      <div className="flex items-center gap-3 ml-auto">
        {okCount   > 0 && <span className="text-emerald-400 flex items-center gap-1"><CheckCircle size={13} /> {okCount} ok</span>}
        {warnCount > 0 && <span className="text-amber-400  flex items-center gap-1"><AlertTriangle size={13} /> {warnCount} warn</span>}
        {errCount  > 0 && <span className="text-red-400    flex items-center gap-1"><XCircle size={13} /> {errCount} error</span>}
      </div>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function ClientReportPage() {
  const { clientId }    = useParams();
  const [searchParams]  = useSearchParams();
  const clientName      = searchParams.get('name');

  const [dateRange, setDateRange] = useState({ from: '', to: '' });
  const [latestRun, setLatestRun] = useState(null);   // null = not yet fetched
  const [fetched, setFetched]     = useState(false);  // true once initial fetch done
  const [loading, setLoading]     = useState(true);   // initial page load
  const [running, setRunning]     = useState(false);  // active run in progress
  const [error, setError]         = useState('');

  // ── Fetch the latest existing run on mount ──────────────────────────────
  const fetchLatestRun = useCallback(async () => {
    try {
      const res = await analyzerClient.get(`/reports/${clientId}/latest`);
      if (res.data && res.data.run_id) {
        setLatestRun(res.data);
        // Pre-fill date range from stored run period
        if (res.data.period?.start_date && !dateRange.from) {
          setDateRange({ from: res.data.period.start_date, to: res.data.period.end_date });
        }
      }
    } catch (err) {
      // 404 → no run yet; any other error → surface it
      if (err?.response?.status !== 404) {
        setError('Failed to load latest report run.');
        console.error(err);
      }
    } finally {
      setFetched(true);
      setLoading(false);
    }
  }, [clientId]);

  useEffect(() => { fetchLatestRun(); }, [fetchLatestRun]);

  // ── Trigger a new run ───────────────────────────────────────────────────
  const handleRun = useCallback(async () => {
    if (!dateRange.from || !dateRange.to) return;
    setError('');
    setRunning(true);
    try {
      const res = await analyzerClient.post(`/reports/${clientId}/run`, {
        start_date: dateRange.from,
        end_date:   dateRange.to,
      });
      setLatestRun(res.data);
    } catch (err) {
      const detail = err?.response?.data?.detail ?? err?.message ?? 'Report run failed.';
      setError(detail);
    } finally {
      setRunning(false);
    }
  }, [clientId, dateRange]);

  const hasResults = latestRun?.results?.length > 0;
  const runReady   = dateRange.from && dateRange.to;

  // ── Render ──────────────────────────────────────────────────────────────
  return (
    <div className="p-8 max-w-8xl mx-auto">
      <div className="glass-panel p-8">

        {/* ── Top bar ── */}
        <div className="flex justify-between items-start mb-6 pb-6 border-b border-glass-border gap-6">
          <div>
            <h2 className="text-2xl font-bold text-text-primary flex items-center gap-3">
              Client Report Analysis
              {clientName && (
                <span className="text-lg font-normal text-text-secondary">— {clientName}</span>
              )}
            </h2>
            <p className="text-text-secondary mt-1">
              Run complex analytics and generate comprehensive reports
            </p>
          </div>

          <div className="flex flex-col items-end gap-2 shrink-0">
            <button
              className="btn btn-primary px-6 py-2.5 shadow-md disabled:opacity-50"
              onClick={handleRun}
              disabled={running || !runReady}
              title={!runReady ? 'Select a date range first' : 'Create a new report run'}
            >
              {running
                ? <><Loader2 size={18} className="animate-spin" /> Running…</>
                : <><RefreshCw size={18} /> Refresh Report Run</>
              }
            </button>
            <DateRangePicker from={dateRange.from} to={dateRange.to} onChange={setDateRange} />
          </div>
        </div>

        {/* ── Error banner ── */}
        {error && (
          <div className="mb-6 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-300 flex items-start gap-2">
            <AlertTriangle size={15} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* ── Content area ── */}
        {loading ? (
          /* Initial skeleton loader */
          <div className="py-24 flex flex-col items-center gap-4 text-text-muted">
            <Loader2 size={32} className="animate-spin text-brand" />
            <p className="text-sm">Loading report data…</p>
          </div>

        ) : !fetched || (!hasResults && !running) ? (
          /* No run exists yet → first-run prompt */
          <FirstRunPrompt
            dateRange={dateRange}
            setDateRange={setDateRange}
            onRun={handleRun}
            running={running}
          />

        ) : running && !hasResults ? (
          /* Running with no prior results */
          <div className="py-24 flex flex-col items-center gap-4 text-text-muted">
            <Loader2 size={32} className="animate-spin text-brand" />
            <p className="text-sm">Executing metrics…</p>
          </div>

        ) : (
          /* Results grid */
          <>
            <RunMetaBar run={latestRun} />

            {/* Running overlay indicator (re-run in progress but old results visible) */}
            {running && (
              <div className="mb-4 flex items-center gap-2 text-sm text-brand">
                <Loader2 size={14} className="animate-spin" />
                Re-running report — results will refresh when complete…
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
              {latestRun.results.map(result => (
                <MetricResultCard key={result.metric_id} result={result} />
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}