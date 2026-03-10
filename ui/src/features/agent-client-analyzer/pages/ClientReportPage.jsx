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
  Sparkles,
  EyeOff,
} from 'lucide-react';
import DateRangePicker from '../components/ui/DateRangePicker';
import { useState, useEffect, useCallback, useMemo, useRef, useReducer } from 'react';
import { createAgentClient } from '@/lib/apiClient';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Label,
  LabelList,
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
 * TOAST SYSTEM
 */

const TOAST_VARIANTS = {
  info:    { bg: 'bg-sky-500/15',     border: 'border-sky-500/30',     icon: Loader2,       iconClass: 'text-sky-400 animate-spin' },
  success: { bg: 'bg-emerald-500/15', border: 'border-emerald-500/30', icon: CheckCircle,   iconClass: 'text-emerald-400' },
  error:   { bg: 'bg-red-500/15',     border: 'border-red-500/30',     icon: AlertTriangle, iconClass: 'text-red-400' },
};

function toastReducer(state, action) {
  switch (action.type) {
    case 'ADD':    return [...state, action.toast];
    case 'REMOVE': return state.filter(t => t.id !== action.id);
    default:       return state;
  }
}

function useToasts() {
  const [toasts, dispatch] = useReducer(toastReducer, []);

  const addToast = useCallback(({ message, variant = 'info', duration = 4000, persistent = false }) => {
    const id = crypto.randomUUID();
    dispatch({ type: 'ADD', toast: { id, message, variant, persistent } });
    if (!persistent) {
      setTimeout(() => dispatch({ type: 'REMOVE', id }), duration);
    }
    return id;
  }, []);

  const removeToast = useCallback((id) => dispatch({ type: 'REMOVE', id }), []);

  return { toasts, addToast, removeToast };
}

function ToastContainer({ toasts, onRemove }) {
  if (!toasts.length) return null;
  return (
    <div className="fixed bottom-6 right-6 z-[9999] flex flex-col gap-2 pointer-events-none">
      {toasts.map(toast => {
        const cfg = TOAST_VARIANTS[toast.variant] ?? TOAST_VARIANTS.info;
        const Icon = cfg.icon;
        return (
          <div
            key={toast.id}
            className={`flex items-center gap-3 px-4 py-3 rounded-xl border ${cfg.bg} ${cfg.border} shadow-2xl backdrop-blur-xl pointer-events-auto min-w-[280px] max-w-[380px] animate-in slide-in-from-bottom-2`}
          >
            <Icon size={15} className={`shrink-0 ${cfg.iconClass}`} />
            <span className="text-sm text-text-primary font-medium flex-1">{toast.message}</span>
            <button onClick={() => onRemove(toast.id)} className="text-text-muted hover:text-text-primary ml-1 shrink-0">
              <XCircle size={14} />
            </button>
          </div>
        );
      })}
    </div>
  );
}

/**
 * CONFIGURATIONS & THEMING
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

const DEFAULT_CHART_COLORS = [
  '#3b82f6', // Brand Blue
  '#8b5cf6', // Purple
  '#10b981', // Emerald
  '#f59e0b', // Amber
  '#ef4444', // Red
  '#06b6d4', // Cyan
  '#ec4899', // Pink
  '#84cc16', // Lime
];

const DEFAULT_WIDGET_SIZES = {
  scalar: { cols: 1, minH: 220 },
  bar:    { cols: 2, minH: 360 },
  pie:    { cols: 2, minH: 360 },
  donut:  { cols: 2, minH: 360 },
  line:   { cols: 2, minH: 360 },
  table:  { cols: 3, minH: 380 },
  error:  { cols: 1, minH: 220 },
};

/**
 * HELPERS
 */

const getColors = (result) => {
  // Priority: backend colorScheme > fallback palette
  return result.visualisation_config?.colorScheme || DEFAULT_CHART_COLORS;
};

/**
 * Returns the number of data points in a result's payload.
 * Works for array payloads (bar/pie/line/table) and scalar values.
 */
function getDataSize(result) {
  if (Array.isArray(result.resolved_payload)) return result.resolved_payload.length;
  if (result.resolved_value != null) return 1;
  return 0;
}

/**
 * Determines the default widget size (cols + minH) based on both the
 * widget type and the number of data points in the payload.
 *
 * Rules:
 *  - Small  (≤ 4 items):  shrink toward minimum footprint
 *  - Medium (5–12 items): use the standard DEFAULT_WIDGET_SIZES
 *  - Large  (> 12 items): expand cols and height to avoid cramping
 */
function getDataDrivenSize(widgetType, dataSize) {
  const base = DEFAULT_WIDGET_SIZES[widgetType] ?? DEFAULT_WIDGET_SIZES.scalar;

  if (widgetType === 'scalar' || widgetType === 'error' || widgetType === 'no_data') {
    return base; // scalar / error cards are always 1-col regardless of data
  }

  if (dataSize <= 4) {
    // Small dataset — compact card
    return { cols: Math.max(1, base.cols - 1), minH: Math.max(220, base.minH - 80) };
  }

  if (dataSize > 12) {
    // Large dataset — needs more room
    if (widgetType === 'table') {
      return { cols: 3, minH: Math.min(600, base.minH + Math.floor((dataSize - 12) / 5) * 40) };
    }
    return { cols: Math.min(3, base.cols + 1), minH: Math.min(560, base.minH + 60) };
  }

  // Medium dataset — use defaults
  return base;
}

function inferWidgetType(result) {
  if (result.status === 'error') return 'error';
  if (result.status === 'no_data' || !result.resolved_payload) return 'no_data';

  // 1. Check explicit chart_type from backend
  const suggested = result.visualisation_config?.chart_type?.toLowerCase();
  const supported = ['bar', 'pie', 'donut', 'line', 'table', 'scalar'];
  
  if (supported.includes(suggested)) return suggested;

  // 2. Fallback heuristic if chart_type is missing
  if (result.output_type === 'scalar') return 'scalar';
  if (result.output_type === 'timeseries') return 'line';
  if (result.output_type === 'categorical') {
    return Array.isArray(result.resolved_payload) && result.resolved_payload.length <= 6 ? 'donut' : 'bar';
  }

  return 'table';
}

function normalizeWidget(result, index) {
  const widgetType = inferWidgetType(result);
  const dataSize   = getDataSize(result);
  const size       = getDataDrivenSize(widgetType, dataSize);

  return {
    ...result,
    id: result.result_id || result.metric_id || `${result.metric_slug}-${index}`,
    widgetType,
    cols: size.cols,
    minH: size.minH,
  };
}

/**
 * VIVID CHART COMPONENTS
 */

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-background-secondary border border-glass-border rounded-lg px-3 py-2 text-xs shadow-xl backdrop-blur-md">
      {label && <div className="text-text-muted mb-1 font-medium">{label}</div>}
      {payload.map((item, i) => (
        <div key={i} className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full" style={{ backgroundColor: item.color || item.fill }} />
          <span className="text-text-primary font-semibold">
            {item.name}: {Number(item.value).toLocaleString()}
          </span>
        </div>
      ))}
    </div>
  );
}

function ScalarWidget({ result }) {
  console.log(result)
  const val = result.resolved_value;
  return (
    <div className="flex h-full flex-col justify-center">
      <div className="flex items-baseline gap-2">
        <span className="text-5xl font-bold text-text-primary tracking-tight tabular-nums">
          {val != null ? (Number.isInteger(val) ? val : parseFloat(val).toFixed(2)) : '—'}
        </span>
        {result.metric_unit && <span className="text-lg text-text-muted font-medium">{result.metric_unit}</span>}
      </div>
      <p className="text-[10px] text-text-muted mt-4 uppercase tracking-[0.2em] font-bold">Primary Metric</p>
    </div>
  );
}

function BarWidget({ result }) {
  const colors = getColors(result);
  const data = Array.isArray(result.resolved_payload) 
    ? result.resolved_payload.map(row => ({ name: row.key, value: Number(row.value) }))
    : [];
  const config = result.visualisation_config || {};

  if (!data.length) return <NoDataWidget />;

  return (
    <div className="h-full w-full min-h-[260px] mt-4">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 12, right: 12, left: -4, bottom: 12 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
          <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 12 }} axisLine={false} tickLine={false}>
            {config.x_label && <Label value={config.x_label} offset={-5} position="insideBottom" fill="#64748b" fontSize={12} fontStyle="italic" />}
          </XAxis>
          <YAxis tick={{ fill: '#94a3b8', fontSize: 12 }} axisLine={false} tickLine={false}>
             {config.y_label && <Label value={config.y_label} angle={-90} position="insideLeft" style={{ textAnchor: 'middle', fill: '#64748b', fontSize: 12 }} offset={10} />}
          </YAxis>
          <Tooltip content={<ChartTooltip />} cursor={{ fill: 'rgba(255,255,255,0.05)' }} />
          <Bar dataKey="value" radius={[2, 2, 0, 0]} barSize={48}>
            <LabelList dataKey="value" position="top" fill="rgba(170,170,170,0.8)" fontSize={11} offset={10} />
            {data.map((_, index) => (
              <Cell key={`cell-${index}`} fill={colors[index % colors.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function PieDonutWidget({ result, isDonut = false }) {
  const colors = getColors(result);
  const sortedData = result.resolved_payload.sort((a, b) => a.key - b.key);
  const data = Array.isArray(result.resolved_payload) 
    ? sortedData.map(row => ({ name: `${result.metric_name} ${row.key}`, value: Number(row.value) }))
    : [];

  if (!data.length) return <NoDataWidget />;

  return (
    <div className="h-full w-full min-h-[260px] mt-4 flex items-center">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            innerRadius={isDonut ? "62%" : "0%"}
            outerRadius="88%"
            paddingAngle={isDonut ? 4 : 0}
            dataKey="value"
            stroke="none"
          >
            <LabelList
              dataKey="value"
              position="inside"
              fill="#ffffff"
              fontSize={11}
              fontWeight={600}
              formatter={(v) => Number(v).toLocaleString()}
            />
            {data.map((_, index) => (
              <Cell key={`cell-${index}`} fill={colors[index % colors.length]} />
            ))}
          </Pie>
          <Tooltip content={<ChartTooltip />} />
        </PieChart>
      </ResponsiveContainer>
      <div className="flex flex-col gap-2 max-w-[150px] pr-4">
        {data.slice(0, 6).map((entry, i) => (
          <div key={i} className="flex items-center justify-between gap-3 min-w-0">
            <div className="flex items-center gap-2 min-w-0">
              <div className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: colors[i % colors.length] }} />
              <span className="text-[11px] text-text-secondary truncate">{entry.name}</span>
            </div>
            <span className="text-[11px] font-mono text-text-muted">{entry.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function LineWidget({ result }) {
  const colors = getColors(result);
  const data = Array.isArray(result.resolved_payload) 
    ? result.resolved_payload.map(row => ({ name: row.date || row.key, value: Number(row.value) }))
    : [];

  if (!data.length) return <NoDataWidget />;

  return (
    <div className="h-full w-full min-h-[260px] mt-4">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
          <defs>
            <linearGradient id={`color-${result.id}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={colors[0]} stopOpacity={0.3} />
              <stop offset="95%" stopColor={colors[0]} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
          <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
          <Tooltip content={<ChartTooltip />} />
          <Area 
            type="monotone" 
            dataKey="value" 
            stroke={colors[0]} 
            strokeWidth={3} 
            fillOpacity={1} 
            fill={`url(#color-${result.id})`} 
          >
            <LabelList dataKey="value" position="top" fill="#94a3b8" fontSize={10} offset={6} formatter={(v) => Number(v).toLocaleString()} />
          </Area>
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function TableWidget({ result }) {
  const rows = Array.isArray(result.resolved_payload) ? result.resolved_payload : [];
  const columns = rows.length ? Object.keys(rows[0]) : [];

  if (!rows.length) return <NoDataWidget />;

  return (
    <div className="mt-4 rounded-xl border border-glass-border bg-white/5 overflow-hidden flex-1 flex flex-col">
      <div className="overflow-auto flex-1 max-h-[400px]">
        <table className="w-full text-xs text-left">
          <thead className="sticky top-0 bg-background-secondary/95 backdrop-blur-sm z-10">
            <tr className="border-b border-glass-border">
              {columns.map(col => (
                <th key={col} className="px-4 py-3 font-bold text-text-muted uppercase tracking-wider">{col}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {rows.map((row, i) => (
              <tr key={i} className="hover:bg-white/5 transition-colors">
                {columns.map(col => (
                  <td key={col} className="px-4 py-3 text-text-primary align-top">{String(row[col] ?? '—')}</td>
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
    <div className="mt-4 p-4 rounded-xl border border-red-500/20 bg-red-500/5 text-red-400 text-xs font-mono leading-relaxed">
      <div className="flex items-center gap-2 mb-2 font-bold uppercase tracking-wider">
        <AlertTriangle size={14} /> Error Executing Metric
      </div>
      {result.error || 'The backend failed to return data for this widget.'}
    </div>
  );
}

function NoDataWidget() {
  return (
    <div className="flex flex-col items-center justify-center h-full py-10 text-text-muted opacity-50">
      <ClipboardList size={32} strokeWidth={1} />
      <p className="text-xs mt-2">No data available for selected period</p>
    </div>
  );
}

/**
 * UI CONTROLS & WRAPPERS
 */

function WidgetBody({ result }) {
  console.log(result)
  const showChart = result.settings?.showChart !== false;
  if (!showChart) return <TableWidget result={result} />;

  switch (result.widgetType) {
    case 'no_data': return <ScalarWidget result={result} />;
    case 'bar':    return <BarWidget result={result} />;
    case 'pie':    return <PieDonutWidget result={result} isDonut={false} />;
    case 'donut':  return <PieDonutWidget result={result} isDonut={true} />;
    case 'line':   return <LineWidget result={result} />;
    case 'table':  return <TableWidget result={result} />;
    case 'error':  return <ErrorWidget result={result} />;
    default:       return <NoDataWidget />;
  }
}

function WidgetMenu({ result, onToggleSetting }) {
  const [open, setOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const click = (e) => menuRef.current && !menuRef.current.contains(e.target) && setOpen(false);
    document.addEventListener('mousedown', click);
    return () => document.removeEventListener('mousedown', click);
  }, []);

  return (
    <div className="relative" ref={menuRef}>
      <button onClick={() => setOpen(!open)} className="p-1.5 rounded-lg border border-glass-border text-text-muted hover:text-text-primary hover:bg-white/5">
        <MoreHorizontal size={13} />
      </button>
      {open && (
        <div className="absolute right-0 top-full mt-2 w-48 rounded-xl border border-glass-border bg-background-secondary shadow-2xl z-50 p-2 backdrop-blur-xl">
           <button
            className="w-full flex items-center justify-between rounded-lg px-3 py-2 text-xs text-text-secondary hover:bg-white/5 hover:text-text-primary"
            onClick={() => onToggleSetting(result.id, 'showChart')}
          >
            <span>{result.settings?.showChart === false ? 'Show Chart' : 'Show Table'}</span>
            {result.settings?.showChart === false ? <BarChart2 size={13} /> : <Table2 size={13} />}
          </button>
        </div>
      )}
    </div>
  );
}

function StatusBadge({ status }) {
  const cfg = STATUS_CONFIG[status] ?? STATUS_CONFIG.no_data;
  const Icon = cfg.icon;
  return (
    <span className={`inline-flex items-center gap-1.5 text-[10px] font-bold uppercase px-2 py-1 rounded-md border ${cfg.color} ${cfg.bg} ${cfg.border}`}>
      <Icon size={10} />
      {status?.replace('_', ' ') ?? 'unknown'}
    </span>
  );
}

function ModeBadge({ mode }) {
  const cfg = MODE_CONFIG[mode] ?? MODE_CONFIG.tool;
  return (
    <span className={`inline-flex items-center text-[10px] font-bold uppercase px-2 py-1 rounded-md border ${cfg.color} ${cfg.bg} ${cfg.border}`}>
      {cfg.label}
    </span>
  );
}

function SortableMetricCard({ result, onResizeDragStart, onToggleSetting }) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({ id: result.id });
  const OutputIcon = OUTPUT_ICON[result.output_type] ?? Hash;
  const statusCfg = STATUS_CONFIG[result.status] ?? STATUS_CONFIG.no_data;

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    gridColumn: `span ${result.cols}`,
    minHeight: result.minH,
  };

  return (
    <div ref={setNodeRef} style={style} className="min-w-0">
      <div className={`glass-panel p-5 border ${statusCfg.border} flex flex-col group h-full relative min-w-0 overflow-hidden hover:border-white/20 transition-colors`}>
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0">
            <button {...attributes} {...listeners} className="text-text-muted hover:text-text-primary cursor-grab active:cursor-grabbing shrink-0">
              <GripVertical size={14} />
            </button>
            <div className="p-1.5 rounded-lg bg-white/5 border border-glass-border">
              <OutputIcon size={14} className="text-text-muted" />
            </div>
            <h3 className="text-sm font-bold text-text-primary truncate">{result.metric_name}</h3>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <ModeBadge mode={result.mode} />
            <StatusBadge status={result.status} />
            <WidgetMenu result={result} onToggleSetting={onToggleSetting} />
          </div>
        </div>

        <div className="flex items-center justify-between gap-3 mt-1.5 ml-8">
          <p className="text-[10px] text-text-muted font-mono truncate tracking-tight uppercase opacity-60">{result.metric_slug}</p>
        </div>

        <div className="flex-1 min-w-0 flex flex-col">
          <WidgetBody result={result} />
        </div>

        <div onPointerDown={(e) => onResizeDragStart(e, result.id)} className="absolute bottom-1 right-1 w-4 h-4 cursor-se-resize opacity-0 group-hover:opacity-40 transition-opacity">
           <div className="absolute bottom-1 right-1 w-2 h-2 border-r-2 border-b-2 border-white" />
        </div>
      </div>
    </div>
  );
}

/**
 * MAIN PAGE COMPONENT
 */

export default function ClientReportPage() {
  const { clientId }   = useParams();
  const [searchParams] = useSearchParams();
  const clientName     = searchParams.get('name');
  const [aiAnalysis, setAiAnalysis]     = useState('');
  const [aiLoading, setAiLoading]       = useState(false);
  const [showAiPanel, setShowAiPanel]   = useState(false);
  const [dateRange, setDateRange] = useState({ from: '', to: '' });
  const [latestRun, setLatestRun] = useState(null);
  const [fetched, setFetched]     = useState(false);
  const [loading, setLoading]     = useState(true);
  const [running, setRunning]     = useState(false);
  const [error, setError]         = useState('');
  const [layout, setLayout]       = useState({});
  const resizeRef   = useRef(null);
  const pollRef     = useRef(null);   // holds the polling interval id

  const { toasts, addToast, removeToast } = useToasts();
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  // ── Stop any in-flight poll ──────────────────────────────────────────────
  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  // ── Poll GET /reports/status/{run_id} until no longer 'running' ─────────
  const startPolling = useCallback((runId) => {
    stopPolling();

    pollRef.current = setInterval(async () => {
      try {
        const res = await analyzerClient.get(`/reports/status/${runId}`);
        const data = res.data;

        if (data.status === 'completed') {
          stopPolling();
          setRunning(false);
          setLatestRun(data);
          addToast({ message: 'Report completed successfully.', variant: 'success', duration: 4000 });
        } else if (data.status === 'failed') {
          stopPolling();
          setRunning(false);
          const msg = data.error_message || 'Report run failed on the server.';
          setError(msg);
          addToast({ message: msg, variant: 'error', duration: 6000 });
        }
        // status === 'running' → keep polling
      } catch (err) {
        stopPolling();
        setRunning(false);
        const msg = err?.response?.data?.detail ?? err?.message ?? 'Failed to fetch report status.';
        setError(msg);
        addToast({ message: msg, variant: 'error', duration: 6000 });
      }
    }, 3000); // poll every 3 s
  }, [stopPolling, addToast]);

  // Clean up interval on unmount
  useEffect(() => () => stopPolling(), [stopPolling]);

  // ── Load latest run on mount ─────────────────────────────────────────────
  const fetchLatestRun = useCallback(async () => {
    try {
      const res = await analyzerClient.get(`/reports/${clientId}/latest`);
      if (res.data?.run_id) {
        setLatestRun(res.data);
        if (res.data.period?.start_date && !dateRange.from) {
          setDateRange({ from: res.data.period.start_date, to: res.data.period.end_date });
        }
        // If the server already has a run in progress (e.g. page refresh mid-run), resume polling
        if (res.data.status === 'running') {
          setRunning(true);
          addToast({ message: 'A report run is already in progress…', variant: 'info', persistent: true });
          startPolling(res.data.run_id);
        }
      }
    } catch (err) {
      if (err?.response?.status !== 404) {
        setError('Failed to load latest report run.');
      }
    } finally {
      setFetched(true);
      setLoading(false);
    }
  }, [clientId, dateRange.from, addToast, startPolling]);

  useEffect(() => { fetchLatestRun(); }, [fetchLatestRun]);

  // ── Trigger a new run ────────────────────────────────────────────────────
  const handleRun = useCallback(async () => {
    if (!dateRange.from || !dateRange.to) return;
    setError('');
    setRunning(true);

    // Dismiss any lingering persistent toasts before showing the new one
    toasts.filter(t => t.persistent).forEach(t => removeToast(t.id));

    const toastId = addToast({
      message: 'Report queued — analysing metrics…',
      variant: 'info',
      persistent: true,    // stays until we replace it with success/error
    });

    try {
      // POST now returns 202 immediately with status='running'
      const res = await analyzerClient.post(`/reports/${clientId}/run`, {
        start_date: dateRange.from,
        end_date:   dateRange.to,
      });

      const { run_id, status } = res.data;

      if (status === 'completed') {
        // Unlikely but handle: backend finished synchronously
        removeToast(toastId);
        setLatestRun(res.data);
        setRunning(false);
        addToast({ message: 'Report completed.', variant: 'success', duration: 4000 });
      } else {
        // Expected path: status === 'running' → start polling
        startPolling(run_id);
      }
    } catch (err) {
      stopPolling();
      setRunning(false);
      removeToast(toastId);
      const msg = err?.response?.data?.detail ?? err?.message ?? 'Report run failed.';
      setError(msg);
      addToast({ message: msg, variant: 'error', duration: 6000 });
    }
  }, [clientId, dateRange, addToast, removeToast, toasts, startPolling, stopPolling]);

  const handleAnalyze = useCallback(async () => {
    if (!latestRun) return;
    setAiLoading(true);
    setShowAiPanel(true);
    setAiAnalysis('');
    try {
      const res = await analyzerClient.post(`/reports/analyze`, { run: latestRun?.results });
      setAiAnalysis(res.data?.insights ?? 'No insights returned.');
    } catch (err) {
      setAiAnalysis('Failed to generate analysis. Please try again.');
    } finally {
      setAiLoading(false);
    }
  }, [latestRun]);  

  const widgets = useMemo(() => {
    const base = latestRun?.results?.map(normalizeWidget) ?? [];
    return base.map((item) => ({
      ...item,
      ...(layout[item.id] ?? {}),
      settings: {
        showChart: layout[item.id]?.settings?.showChart ?? true,
      },
    })).sort((a, b) => a.sort_order - b.sort_order);
  }, [latestRun, layout]);

  const handleToggleSetting = useCallback((id, settingKey) => {
    setLayout((prev) => ({
      ...prev,
      [id]: {
        ...(prev[id] ?? {}),
        settings: {
          ...(prev[id]?.settings ?? { showChart: true }),
          [settingKey]: !(prev[id]?.settings?.[settingKey] ?? true),
        },
      },
    }));
  }, []);

  const handleResizeDragStart = useCallback((event, id) => {
    event.preventDefault();
    const widget = widgets.find((w) => w.id === id);
    if (!widget) return;
    resizeRef.current = { id, startX: event.clientX, startY: event.clientY, startCols: widget.cols, startMinH: widget.minH };
  }, [widgets]);

  useEffect(() => {
    const move = (e) => {
      const active = resizeRef.current;
      if (!active) return;
      const deltaX = e.clientX - active.startX;
      const deltaY = e.clientY - active.startY;
      const nextCols = Math.max(1, Math.min(3, active.startCols + Math.round(deltaX / 250)));
      const nextMinH = Math.max(200, Math.min(800, active.startMinH + Math.round(deltaY / 20) * 20));
      setLayout(p => ({ ...p, [active.id]: { ...p[active.id], cols: nextCols, minH: nextMinH } }));
    };
    const up = () => resizeRef.current = null;
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    return () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); };
  }, []);
  const fmt = (d) => d ? new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }) : ''; 
  const handleDragEnd = useCallback((event) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = latestRun.results.findIndex(item => (item.result_id || item.metric_id) === active.id);
    const newIndex = latestRun.results.findIndex(item => (item.result_id || item.metric_id) === over.id);
    setLatestRun(prev => ({ ...prev, results: arrayMove(prev.results, oldIndex, newIndex) }));
  }, [latestRun]);

  return (
    <div className="p-8 max-w-[1600px] mx-auto min-h-screen">
      <ToastContainer toasts={toasts} onRemove={removeToast} />
      <div className="glass-panel p-8">
        <div className="flex justify-between items-start mb-8 pb-8 border-b border-glass-border gap-6">
          <div>
            <h2 className="text-3xl font-black text-text-primary tracking-tight flex items-center gap-3">
              Reporting Intelligence
              {clientName && <span className="text-xl font-medium text-text-muted">/ {clientName}</span>}
            </h2>
            <p className="text-text-secondary mt-2 text-sm font-medium">Deep analysis of client performance and operational metrics.</p>
            <div>
            <p className="text-text-secondary mt-2 text-sm font-medium">Reporting for Period: <span className="font-medium bg-glass-border px-2 py-1 rounded border border-glass-border text-glass-text">{fmt(latestRun?.period?.start_date)} - {fmt(latestRun?.period?.end_date)}</span></p>
          </div>
          </div>
          <div className="flex flex-col items-end gap-3 shrink-0">
            <div className="flex items-center gap-3">
              <DateRangePicker from={dateRange.from} to={dateRange.to} onChange={setDateRange} />
              <button className="btn btn-primary px-6 py-2.5 shadow-xl disabled:opacity-50" onClick={handleRun} disabled={running || !dateRange.from}>
                {running ? <Loader2 size={18} className="animate-spin" /> : <RefreshCw size={18} />}
                <span>{running ? 'Analysing…' : 'Run Analysis'}</span>
              </button>
              <div className="flex items-center gap-3">
                <button
                  className="btn btn-secondary px-6 py-2.5 shadow-xl disabled:opacity-50 flex items-center gap-2"
                  onClick={handleAnalyze}
                  disabled={aiLoading || running}
                >
                  {aiLoading ? <Loader2 size={18} className="animate-spin" /> : <Sparkles size={18} />}
                  <span>{aiLoading ? 'Analysing…' : 'Analyze with AI'}</span>
                </button>
            </div>
            </div>
            
          </div>
        </div>

        {error && (
          <div className="mb-6 rounded-xl border border-red-500/20 bg-red-500/10 p-4 text-sm text-red-300 flex items-start gap-3">
            <AlertTriangle size={18} className="shrink-0" />
            <p className="font-medium">{error}</p>
          </div>
        )}

        {loading ? (
          <div className="py-40 flex flex-col items-center gap-4">
            <Loader2 size={40} className="animate-spin text-brand" />
            <span className="text-text-muted font-bold tracking-widest uppercase text-xs">Fetching latest data</span>
          </div>
        ) : !fetched || (!latestRun?.results?.length && !running) ? (
          <FirstRunPrompt dateRange={dateRange} setDateRange={setDateRange} onRun={handleRun} running={running} />
        ) : (
          <>
          <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
            <SortableContext items={widgets.map(w => w.id)} strategy={rectSortingStrategy}>
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6 auto-rows-min">
                {widgets.map((w) => (
                  <SortableMetricCard key={w.id} result={w} onResizeDragStart={handleResizeDragStart} onToggleSetting={handleToggleSetting} />
                ))}
              </div>
            </SortableContext>
          </DndContext>
          {showAiPanel && (
            <div className="mb-6 rounded-xl border border-purple-500/20 bg-purple-500/5 p-6">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Sparkles size={16} className="text-purple-400" />
                  <span className="text-sm font-bold text-purple-300 uppercase tracking-widest">AI Insights</span>
                </div>
                <button onClick={() => setShowAiPanel(false)} className="text-text-muted hover:text-text-primary">
                  <XCircle size={16} />
                </button>
              </div>
              {aiLoading ? (
                <div className="flex items-center gap-3 text-text-muted">
                  <Loader2 size={16} className="animate-spin text-purple-400" />
                  <span className="text-sm">Generating insights from your report data…</span>
                </div>
              ) : (
                <p className="text-sm text-text-secondary leading-relaxed whitespace-pre-wrap">{aiAnalysis}</p>
              )}
            </div>
          )}
          </>
        )}
      </div>
    </div>
  );
}

function FirstRunPrompt({ dateRange, setDateRange, onRun, running }) {
  return (
    <div className="flex flex-col items-center justify-center py-32 text-center">
      <div className="w-20 h-20 rounded-3xl bg-brand/10 border border-brand/20 flex items-center justify-center mb-6 shadow-2xl">
        <TrendingUp size={36} className="text-brand" />
      </div>
      <h3 className="text-2xl font-bold text-text-primary">Generate Your First Report</h3>
      <p className="text-text-secondary mt-3 max-w-md mx-auto">Select a timeframe to begin analyzing client metrics and generating visualizations.</p>
      <div className="mt-8 flex flex-col items-center gap-4">
        <DateRangePicker from={dateRange.from} to={dateRange.to} onChange={setDateRange} />
        <button className="btn btn-primary px-10 py-3 rounded-xl text-base shadow-2xl" onClick={onRun} disabled={!dateRange.from || running}>
          {running ? <Loader2 size={20} className="animate-spin" /> : <Play size={20} />}
          Start Analysis
        </button>
      </div>
    </div>
  );
}