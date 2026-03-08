import { useParams, useSearchParams } from 'react-router-dom';
import {
  Play,
  RefreshCw,
  BarChart2,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Loader2,
  ClipboardList,
  TrendingUp,
  Hash,
  GripVertical,
  MoreHorizontal,
  PieChart as PieChartIcon,
  Table2,
  Eye,
  EyeOff,
} from 'lucide-react';
import DateRangePicker from '../components/ui/DateRangePicker';
import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { createAgentClient } from '@/lib/apiClient';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import {
  DndContext,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
} from '@dnd-kit/core';
import {
  SortableContext,
  rectSortingStrategy,
  useSortable,
  arrayMove,
} from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';

const analyzerClient = createAgentClient('agent-client-analyzer');

/**
 * Keeps your app theming intact.
 * No backend contract changes.
 * Frontend decides widget type from existing payload.
 * Because naturally the UI has to be psychic when backend won’t help.
 */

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
  table:       Table2,
  pie:         PieChartIcon,
};

const CHART_COLORS = [
  'var(--color-brand, #3b82f6)',
  '#8b5cf6',
  '#10b981',
  '#f59e0b',
  '#ef4444',
  '#06b6d4',
  '#ec4899',
  '#84cc16',
];

const DEFAULT_WIDGET_SIZES = {
  scalar:      { cols: 1, minH: 220 },
  bar:         { cols: 2, minH: 340 },
  donut:       { cols: 2, minH: 340 },
  line:        { cols: 2, minH: 340 },
  table:       { cols: 3, minH: 360 },
  error:       { cols: 2, minH: 220 },
  no_data:     { cols: 1, minH: 220 },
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

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-background-secondary border border-glass-border rounded-lg px-3 py-2 text-xs text-text-primary shadow-lg">
      {label && <div className="text-text-muted mb-1">{label}</div>}
      {payload.map((item, i) => (
        <div key={i} className="font-medium">
          {item.name}: {Number(item.value ?? 0).toLocaleString()}
        </div>
      ))}
    </div>
  );
}

function inferWidgetType(result) {
  if (result.status === 'error') return 'error';
  if (result.status === 'no_data') return 'no_data';

  if (result.output_type === 'scalar') return 'scalar';
  if (result.output_type === 'timeseries') return 'line';

  if (result.output_type === 'categorical') {
    const rows = Array.isArray(result.resolved_payload) ? result.resolved_payload : [];
    if (rows.length > 0 && rows.length <= 6) return 'donut';
    return 'bar';
  }

  if (Array.isArray(result.resolved_payload) && result.resolved_payload.length > 0 && typeof result.resolved_payload[0] === 'object') {
    return 'table';
  }

  return 'scalar';
}

function normalizeWidget(result, index) {
  const widgetType = inferWidgetType(result);
  const size = DEFAULT_WIDGET_SIZES[widgetType] ?? DEFAULT_WIDGET_SIZES.scalar;

  return {
    id: result.result_id ?? result.metric_id ?? `${result.metric_slug}-${index}`,
    metric_id: result.metric_id,
    metric_name: result.metric_name,
    metric_slug: result.metric_slug,
    metric_unit: result.metric_unit,
    output_type: result.output_type,
    mode: result.mode,
    status: result.status,
    resolved_value: result.resolved_value,
    resolved_payload: result.resolved_payload,
    error: result.error,
    fetched_at: result.fetched_at,
    widgetType,
    cols: size.cols,
    minH: size.minH,
  };
}

function ScalarWidget({ result }) {
  const val = result.resolved_value;
  return (
    <div className="flex h-full flex-col justify-between">
      <div className="flex items-end gap-2 mt-3">
        <span className="text-4xl font-bold text-text-primary tabular-nums">
          {val !== null && val !== undefined ? Number(val).toLocaleString(undefined, { maximumFractionDigits: 2 }) : '—'}
        </span>
        {result.metric_unit && (
          <span className="text-sm text-text-muted mb-1">{result.metric_unit}</span>
        )}
      </div>
      <div className="mt-6 grid grid-cols-2 gap-2">
        <div className="rounded-lg border border-glass-border bg-white/5 p-3">
          <p className="text-[10px] uppercase tracking-wide text-text-muted">Mode</p>
          <p className="text-sm text-text-primary mt-1">{result.mode}</p>
        </div>
        <div className="rounded-lg border border-glass-border bg-white/5 p-3">
          <p className="text-[10px] uppercase tracking-wide text-text-muted">Type</p>
          <p className="text-sm text-text-primary mt-1">{result.output_type}</p>
        </div>
      </div>
    </div>
  );
}

function BarWidget({ result }) {
  const rows = Array.isArray(result.resolved_payload) ? result.resolved_payload : [];
  const data = rows.map((row, i) => ({
    name: String(row.key ?? `Item ${i + 1}`),
    value: Number(row.value ?? 0),
  }));
  const showChart = result.settings?.showChart !== false;
  const showLegend = result.settings?.showLegend !== false;
  const hasSidePanel = showLegend;

  if (!data.length) return <p className="text-sm text-text-muted mt-3">No data returned.</p>;

  return (
    <div className={`mt-3 grid gap-4 items-start ${hasSidePanel ? 'grid-cols-1 xl:grid-cols-[minmax(0,1fr)_200px]' : 'grid-cols-1'}`}>
      {showChart && (
        <div className="min-w-0 h-[clamp(220px,42vh,360px)] w-full rounded-lg border border-glass-border bg-white/5 p-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.08)" vertical={false} />
              <XAxis dataKey="name" tick={{ fill: 'var(--color-text-muted, #94a3b8)', fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: 'var(--color-text-muted, #94a3b8)', fontSize: 11 }} axisLine={false} tickLine={false} width={36} />
              <Tooltip content={<ChartTooltip />} cursor={{ fill: 'rgba(255,255,255,0.03)' }} />
              <Bar dataKey="value" radius={[8, 8, 0, 0]} fill="var(--color-brand, #3b82f6)">
                {data.map((_, i) => (
                  <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {showLegend && (
        <div className="min-w-0 space-y-2 self-stretch">
          {data.map((row, i) => (
            <div key={row.name} className="flex items-center justify-between rounded-lg border border-glass-border bg-white/5 px-3 py-2">
              <div className="flex items-center gap-2 min-w-0">
                <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: CHART_COLORS[i % CHART_COLORS.length] }} />
                <span className="text-sm text-text-secondary truncate">{row.name}</span>
              </div>
              <span className="text-sm font-medium text-text-primary tabular-nums">{row.value.toLocaleString()}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function DonutWidget({ result }) {
  const rows = Array.isArray(result.resolved_payload) ? result.resolved_payload : [];
  const data = rows.map((row, i) => ({
    name: String(row.key ?? `Item ${i + 1}`),
    value: Number(row.value ?? 0),
  }));
  const total = data.reduce((sum, row) => sum + row.value, 0);
  const showChart = result.settings?.showChart !== false;
  const showLegend = result.settings?.showLegend !== false;
  const showTotal = result.settings?.showTotal !== false;
  const sideBlocks = [showTotal, showLegend].filter(Boolean).length;
  const compact = result.cols <= 1;
  const chartBlockHeight = compact ? 'h-[260px]' : 'h-[clamp(240px,42vh,360px)]';
  const chartOuterClass = compact
    ? 'grid-cols-1'
    : (sideBlocks > 0 ? 'grid-cols-1 lg:grid-cols-[minmax(280px,1fr)_180px]' : 'grid-cols-1');

  if (!data.length) return <p className="text-sm text-text-muted mt-3">No data returned.</p>;

  return (
    <div className={`mt-3 grid gap-4 items-stretch ${chartOuterClass}`}>
      {showChart && (
        <div className={`min-w-0 w-full rounded-lg border border-glass-border bg-white/5 p-3 ${chartBlockHeight}`}>
          <ResponsiveContainer width="100%" height="100%">
            <PieChart margin={{ top: 12, right: 12, bottom: 12, left: 12 }}>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius={compact ? '52%' : '58%'}
                outerRadius={compact ? '74%' : '84%'}
                paddingAngle={3}
                cx="50%"
                cy="50%"
              >
                {data.map((_, i) => (
                  <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip content={<ChartTooltip />} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      )}

      {sideBlocks > 0 && (
        <div className={`min-w-0 space-y-2 ${compact ? '' : 'self-start'}`}>
          {showTotal && (
            <div className="rounded-lg border border-glass-border bg-white/5 p-3">
              <p className="text-[10px] uppercase tracking-wide text-text-muted">Total</p>
              <p className="text-lg font-semibold text-text-primary mt-1">{total.toLocaleString()}</p>
            </div>
          )}

          {showLegend && data.map((row, i) => (
            <div key={row.name} className="flex items-center justify-between rounded-lg border border-glass-border bg-white/5 px-3 py-2">
              <div className="flex items-center gap-2 min-w-0">
                <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: CHART_COLORS[i % CHART_COLORS.length] }} />
                <span className="text-sm text-text-secondary truncate">{row.name}</span>
              </div>
              <span className="text-sm font-medium text-text-primary tabular-nums">{row.value.toLocaleString()}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function LineWidget({ result }) {
  const rows = Array.isArray(result.resolved_payload) ? result.resolved_payload : [];
  const data = rows.map((row, i) => ({
    name: row.date ?? row.key ?? `Point ${i + 1}`,
    value: Number(row.value ?? 0),
  }));
  const showChart = result.settings?.showChart !== false;
  const showLegend = result.settings?.showLegend !== false;

  if (!data.length) return <p className="text-sm text-text-muted mt-3">No data returned.</p>;

  return (
    <div className={`mt-3 grid gap-4 items-start ${showLegend ? 'grid-cols-1 xl:grid-cols-[minmax(0,1fr)_180px]' : 'grid-cols-1'}`}>
      {showChart && (
        <div className="min-w-0 h-[clamp(220px,42vh,360px)] w-full rounded-lg border border-glass-border bg-white/5 p-3">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
              <defs>
                <linearGradient id={`area-${result.metric_id}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="var(--color-brand, #3b82f6)" stopOpacity={0.30} />
                  <stop offset="95%" stopColor="var(--color-brand, #3b82f6)" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="rgba(255,255,255,0.08)" vertical={false} />
              <XAxis dataKey="name" tick={{ fill: 'var(--color-text-muted, #94a3b8)', fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: 'var(--color-text-muted, #94a3b8)', fontSize: 11 }} axisLine={false} tickLine={false} width={36} />
              <Tooltip content={<ChartTooltip />} />
              <Area type="monotone" dataKey="value" stroke="var(--color-brand, #3b82f6)" fill={`url(#area-${result.metric_id})`} strokeWidth={2.5} />
              <Line type="monotone" dataKey="value" stroke="var(--color-brand, #3b82f6)" dot={{ r: 3 }} strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}

      {showLegend && (
        <div className="rounded-lg border border-glass-border bg-white/5 p-3 self-start">
          <p className="text-[10px] uppercase tracking-wide text-text-muted">Series</p>
          <div className="mt-3 flex items-center gap-2 min-w-0">
            <span className="w-2.5 h-2.5 rounded-full bg-brand shrink-0" />
            <span className="text-sm text-text-primary truncate">Value</span>
          </div>
        </div>
      )}
    </div>
  );
}

function TableWidget({ result }) {
  const rows = Array.isArray(result.resolved_payload) ? result.resolved_payload : [];
  const columns = rows.length ? Object.keys(rows[0]) : [];

  if (!rows.length) return <p className="text-sm text-text-muted mt-3">No data returned.</p>;

  return (
    <div className="mt-3 rounded-lg border border-glass-border bg-white/5 overflow-hidden">
      <div className="max-h-[280px] overflow-auto">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-background-secondary/95 backdrop-blur-sm z-10">
            <tr>
              {columns.map((col) => (
                <th key={col} className="px-3 py-2 text-left text-text-secondary border-b border-glass-border font-medium">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index} className="border-b border-glass-border/60 hover:bg-white/5">
                {columns.map((col) => (
                  <td key={col} className="px-3 py-2 text-text-primary align-top">
                    {String(row[col] ?? '—')}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ErrorWidget({ result }) {
  return (
    <div className="mt-3 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-300 flex items-start gap-2">
      <AlertTriangle size={15} className="mt-0.5 shrink-0" />
      <span className="font-mono text-xs leading-relaxed">{result.error ?? 'Unknown error'}</span>
    </div>
  );
}

function NoDataWidget() {
  return <p className="text-sm text-text-muted mt-3">No data available for this period.</p>;
}

function WidgetBody({ result }) {
  switch (result.widgetType) {
    case 'scalar': return <ScalarWidget result={result} />;
    case 'bar': return <BarWidget result={result} />;
    case 'donut': return <DonutWidget result={result} />;
    case 'line': return <LineWidget result={result} />;
    case 'table': return <TableWidget result={result} />;
    case 'error': return <ErrorWidget result={result} />;
    case 'no_data': return <NoDataWidget />;
    default: return <NoDataWidget />;
  }
}

function WidgetMenu({ result, onToggleSetting }) {
  const [open, setOpen] = useState(false);
  const menuRef = useRef(null);
  const canToggleChart = ['bar', 'donut', 'line'].includes(result.widgetType);
  const canToggleLegend = ['bar', 'donut', 'line'].includes(result.widgetType);
  const canToggleTotal = result.widgetType === 'donut';

  useEffect(() => {
    function handleClickOutside(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setOpen(false);
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const ToggleRow = ({ label, settingKey, enabled }) => (
    <button
      type="button"
      className="w-full flex items-center justify-between rounded-lg px-3 py-2 text-sm text-text-secondary hover:bg-white/5 hover:text-text-primary"
      onClick={() => onToggleSetting(result.id, settingKey)}
    >
      <span>{label}</span>
      <span className="inline-flex items-center gap-1 text-xs">
        {enabled ? <Eye size={13} /> : <EyeOff size={13} />}
        {enabled ? 'Shown' : 'Hidden'}
      </span>
    </button>
  );

  return (
    <div className="relative" ref={menuRef}>
      <button
        type="button"
        className="p-1.5 rounded-lg border border-glass-border text-text-muted hover:text-text-primary hover:bg-white/5"
        onClick={() => setOpen((v) => !v)}
      >
        <MoreHorizontal size={13} />
      </button>

      {open && (
        <div className="absolute right-0 top-full mt-2 w-52 rounded-xl border border-glass-border bg-background-secondary shadow-xl z-30 p-2">
          <div className="px-3 py-2 text-[10px] uppercase tracking-wide text-text-muted">Widget options</div>
          {canToggleChart && (
            <ToggleRow
              label="Chart"
              settingKey="showChart"
              enabled={result.settings?.showChart !== false}
            />
          )}
          {canToggleLegend && (
            <ToggleRow
              label="Legend"
              settingKey="showLegend"
              enabled={result.settings?.showLegend !== false}
            />
          )}
          {canToggleTotal && (
            <ToggleRow
              label="Total"
              settingKey="showTotal"
              enabled={result.settings?.showTotal !== false}
            />
          )}
        </div>
      )}
    </div>
  );
}

function ResizeHandle({ onResizeDragStart }) {
  return (
    <div
      onPointerDown={onResizeDragStart}
      className="absolute bottom-2 right-2 w-4 h-4 cursor-se-resize opacity-0 group-hover:opacity-100 transition-opacity z-20"
      title="Drag to resize"
    >
      <div className="absolute inset-0 rounded-sm bg-white/5 border border-glass-border" />
      <div className="absolute bottom-[2px] right-[2px] w-2 h-2 border-r-2 border-b-2 border-text-muted" />
    </div>
  );
}

function SortableMetricCard({ result, onResizeDragStart, onToggleSetting }) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({ id: result.id });
  const OutputIcon = OUTPUT_ICON[result.output_type] ?? Hash;
  const statusCfg = STATUS_CONFIG[result.status] ?? STATUS_CONFIG.no_data;

  const showChart = result.settings?.showChart !== false;
  const effectiveMinHeight = showChart ? result.minH : Math.max(220, Math.min(result.minH, 320));

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    gridColumn: `span ${result.cols}`,
    minHeight: effectiveMinHeight,
  };

  return (
    <div ref={setNodeRef} style={style} className="min-w-0">
      <div className={`glass-panel p-5 border ${statusCfg.border} flex flex-col group h-full relative min-w-0 overflow-hidden`}>
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0">
            <button {...attributes} {...listeners} className="text-text-muted hover:text-text-primary cursor-grab active:cursor-grabbing shrink-0">
              <GripVertical size={14} />
            </button>
            <OutputIcon size={14} className="text-text-muted shrink-0 mt-0.5" />
            <h3 className="text-sm font-semibold text-text-primary truncate">{result.metric_name}</h3>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <ModeBadge mode={result.mode} />
            <StatusBadge status={result.status} />
            <WidgetMenu result={result} onToggleSetting={onToggleSetting} />
          </div>
        </div>

        <div className="flex items-center justify-between gap-3 mt-1">
          <p className="text-[11px] text-text-muted font-mono truncate">{result.metric_slug}</p>
        </div>

        <div className="flex-1 min-w-0">
          <WidgetBody result={result} />
        </div>

        <ResizeHandle onResizeDragStart={(e) => onResizeDragStart(e, result.id)} />
      </div>
    </div>
  );
}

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

const toDate = (value) => {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
};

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
          {toDate(run.period?.start_date)} → {toDate(run.period?.end_date)}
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

export default function ClientReportPage() {
  const { clientId }    = useParams();
  const [searchParams]  = useSearchParams();
  const clientName      = searchParams.get('name');

  const [dateRange, setDateRange] = useState({ from: '', to: '' });
  const [latestRun, setLatestRun] = useState(null);
  const [fetched, setFetched]     = useState(false);
  const [loading, setLoading]     = useState(true);
  const [running, setRunning]     = useState(false);
  const [error, setError]         = useState('');
  const [layout, setLayout]       = useState({});
  const resizeRef = useRef(null);

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  const fetchLatestRun = useCallback(async () => {
    try {
      const res = await analyzerClient.get(`/reports/${clientId}/latest`);
      if (res.data && res.data.run_id) {
        setLatestRun(res.data);
        if (res.data.period?.start_date && !dateRange.from) {
          setDateRange({ from: res.data.period.start_date, to: res.data.period.end_date });
        }
      }
    } catch (err) {
      if (err?.response?.status !== 404) {
        setError('Failed to load latest report run.');
        console.error(err);
      }
    } finally {
      setFetched(true);
      setLoading(false);
    }
  }, [clientId, dateRange.from]);

  useEffect(() => { fetchLatestRun(); }, [fetchLatestRun]);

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

  const widgets = useMemo(() => {
    const base = latestRun?.results?.map(normalizeWidget) ?? [];
    return base.map((item) => ({
      ...item,
      ...(layout[item.id] ?? {}),
      settings: {
        showChart: layout[item.id]?.settings?.showChart ?? true,
        showLegend: layout[item.id]?.settings?.showLegend ?? true,
        showTotal: layout[item.id]?.settings?.showTotal ?? true,
      },
    }));
  }, [latestRun, layout]);

  const handleToggleSetting = useCallback((id, settingKey) => {
    setLayout((prev) => ({
      ...prev,
      [id]: {
        ...(prev[id] ?? {}),
        settings: {
          showChart: prev[id]?.settings?.showChart ?? true,
          showLegend: prev[id]?.settings?.showLegend ?? true,
          showTotal: prev[id]?.settings?.showTotal ?? true,
          [settingKey]: !(prev[id]?.settings?.[settingKey] ?? true),
        },
      },
    }));
  }, []);

  const handleResizeDragStart = useCallback((event, id) => {
    event.preventDefault();
    event.stopPropagation();

    const widget = widgets.find((w) => w.id === id);
    if (!widget) return;

    resizeRef.current = {
      id,
      startX: event.clientX,
      startY: event.clientY,
      startCols: widget.cols,
      startMinH: widget.minH,
    };
  }, [widgets]);

  useEffect(() => {
    function handlePointerMove(event) {
      const active = resizeRef.current;
      if (!active) return;

      const deltaX = event.clientX - active.startX;
      const deltaY = event.clientY - active.startY;
      const nextCols = Math.max(1, Math.min(3, active.startCols + Math.round(deltaX / 180)));
      const nextMinH = Math.max(180, Math.min(700, active.startMinH + Math.round(deltaY / 20) * 20));

      setLayout((prev) => ({
        ...prev,
        [active.id]: {
          ...(prev[active.id] ?? {}),
          cols: nextCols,
          minH: nextMinH,
        },
      }));
    }

    function handlePointerUp() {
      resizeRef.current = null;
    }

    window.addEventListener('pointermove', handlePointerMove);
    window.addEventListener('pointerup', handlePointerUp);
    return () => {
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerup', handlePointerUp);
    };
  }, []);

  const handleDragEnd = useCallback((event) => {
    const { active, over } = event;
    if (!over || active.id === over.id || !latestRun?.results?.length) return;

    const current = latestRun.results.map(normalizeWidget);
    const oldIndex = current.findIndex(item => item.id === active.id);
    const newIndex = current.findIndex(item => item.id === over.id);
    if (oldIndex < 0 || newIndex < 0) return;

    const reordered = arrayMove(latestRun.results, oldIndex, newIndex);
    setLatestRun((prev) => ({ ...prev, results: reordered }));
  }, [latestRun]);

  const hasResults = latestRun?.results?.length > 0;
  const runReady   = dateRange.from && dateRange.to;

  return (
    <div className="p-8 max-w-8xl mx-auto">
      <div className="glass-panel p-8">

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

        {error && (
          <div className="mb-6 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-300 flex items-start gap-2">
            <AlertTriangle size={15} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="py-24 flex flex-col items-center gap-4 text-text-muted">
            <Loader2 size={32} className="animate-spin text-brand" />
            <p className="text-sm">Loading report data…</p>
          </div>

        ) : !fetched || (!hasResults && !running) ? (
          <FirstRunPrompt
            dateRange={dateRange}
            setDateRange={setDateRange}
            onRun={handleRun}
            running={running}
          />

        ) : running && !hasResults ? (
          <div className="py-24 flex flex-col items-center gap-4 text-text-muted">
            <Loader2 size={32} className="animate-spin text-brand" />
            <p className="text-sm">Executing metrics…</p>
          </div>

        ) : (
          <>
            <RunMetaBar run={latestRun} />

            {running && (
              <div className="mb-4 flex items-center gap-2 text-sm text-brand">
                <Loader2 size={14} className="animate-spin" />
                Re-running report — results will refresh when complete…
              </div>
            )}

            <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
              <SortableContext items={widgets.map(w => w.id)} strategy={rectSortingStrategy}>
                <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4 auto-rows-auto">
                  {widgets.map((result) => (
                    <SortableMetricCard
                      key={result.id}
                      result={result}
                      onResizeDragStart={handleResizeDragStart}
                      onToggleSetting={handleToggleSetting}
                    />
                  ))}
                </div>
              </SortableContext>
            </DndContext>
          </>
        )}
      </div>
    </div>
  );
}
