import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Loader2, Upload, X } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';

const qbrClient = createAgentClient('agent-digital-qbr');
const WINDOW_OPTIONS = ['7', '15', '30', '60', '90', 'custom'];
const DECK_TYPE_OPTIONS = ['QBR', 'MBR', 'WBR'];
const CHART_COLORS = [
  'var(--color-brand-main)',
  '#10b981',
  '#f59e0b',
  '#3b82f6',
  '#ef4444',
];
const QUARTER_OPTIONS = ['Q1', 'Q2', 'Q3', 'Q4'];
const MONTH_OPTIONS = [
  { value: 1, label: 'January', shortLabel: 'Jan' },
  { value: 2, label: 'February', shortLabel: 'Feb' },
  { value: 3, label: 'March', shortLabel: 'Mar' },
  { value: 4, label: 'April', shortLabel: 'Apr' },
  { value: 5, label: 'May', shortLabel: 'May' },
  { value: 6, label: 'June', shortLabel: 'Jun' },
  { value: 7, label: 'July', shortLabel: 'Jul' },
  { value: 8, label: 'August', shortLabel: 'Aug' },
  { value: 9, label: 'September', shortLabel: 'Sep' },
  { value: 10, label: 'October', shortLabel: 'Oct' },
  { value: 11, label: 'November', shortLabel: 'Nov' },
  { value: 12, label: 'December', shortLabel: 'Dec' },
];

function toIsoDate(input) {
  return new Date(input).toISOString().slice(0, 10);
}

function getDefaultCustomRange(days = 30) {
  const end = new Date();
  const start = new Date(end);
  start.setDate(end.getDate() - (days - 1));
  return {
    start: toIsoDate(start),
    end: toIsoDate(end),
  };
}

function extractErrorMessage(error, fallback) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (detail && typeof detail === 'object') {
    try {
      return JSON.stringify(detail);
    } catch {
      return fallback;
    }
  }
  return error?.message || fallback;
}

function normalizeRows(payload) {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.report?.rows)) return payload.report.rows;
  if (Array.isArray(payload?.data)) return payload.data;
  if (Array.isArray(payload?.rows)) return payload.rows;
  if (Array.isArray(payload?.result)) return payload.result;
  if (Array.isArray(payload?.results)) return payload.results;
  if (Array.isArray(payload?.Results)) return payload.Results;
  return [];
}

function getComparableNumber(value) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatMetricValue(value) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 'N/A';
  if (Number.isInteger(parsed)) return parsed.toLocaleString();
  return parsed.toLocaleString(undefined, { maximumFractionDigits: 1 });
}

function getInventoryCell(row, key, fallback = '-') {
  const value = row?.[key];
  if (value === null || value === undefined || value === '') return fallback;
  if (key === 'Device Count') return formatMetricValue(value);
  return String(value);
}

function computeFallbackWindow(windowKey, customStartDate, customEndDate) {
  if (windowKey === 'custom' && customStartDate && customEndDate) {
    return {
      current_start: customStartDate,
      current_end: customEndDate,
      previous_start: '-',
      previous_end: '-',
    };
  }

  const days = Number(windowKey);
  if (!Number.isFinite(days) || days <= 0) {
    return {
      current_start: '-',
      current_end: '-',
      previous_start: '-',
      previous_end: '-',
    };
  }

  const end = new Date();
  const start = new Date(end);
  start.setDate(end.getDate() - (days - 1));

  const previousEnd = new Date(start);
  previousEnd.setDate(start.getDate() - 1);
  const previousStart = new Date(previousEnd);
  previousStart.setDate(previousEnd.getDate() - (days - 1));

  return {
    current_start: toIsoDate(start),
    current_end: toIsoDate(end),
    previous_start: toIsoDate(previousStart),
    previous_end: toIsoDate(previousEnd),
  };
}

function summarizeBackupCategory(symptomText) {
  const symptom = String(symptomText || '').toLowerCase();
  if (!symptom) return 'Unspecified';
  if (symptom.includes('test restore')) return 'Test Restore';
  if (symptom.includes('fail') || symptom.includes('error')) return 'Failure/Error';
  if (symptom.includes('verify') || symptom.includes('validation')) return 'Verification';
  return 'Other';
}

function normalizeSlaType(value) {
  const normalized = String(value || '').toLowerCase();
  if (normalized.includes('response')) return 'response';
  if (normalized.includes('resolution')) return 'resolution';
  return 'other';
}

function getCurrentQuarter(input = new Date()) {
  return Math.floor(input.getMonth() / 3) + 1;
}

function getCurrentMonth(input = new Date()) {
  return input.getMonth() + 1;
}

function getQuarterDateRange(year, quarter, today = new Date()) {
  const quarterIndex = Number(String(quarter).replace('Q', '')) - 1;
  const start = new Date(Date.UTC(year, quarterIndex * 3, 1));
  const quarterEnd = new Date(Date.UTC(year, quarterIndex * 3 + 3, 0));
  const todayUtc = new Date(Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()));
  const end = quarterEnd > todayUtc ? todayUtc : quarterEnd;
  return {
    startDate: start.toISOString().slice(0, 10),
    endDate: end.toISOString().slice(0, 10),
  };
}

function getMonthDateRange(year, month, today = new Date()) {
  const start = new Date(Date.UTC(year, month - 1, 1));
  const monthEnd = new Date(Date.UTC(year, month, 0));
  const todayUtc = new Date(Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()));
  const end = monthEnd > todayUtc ? todayUtc : monthEnd;
  return {
    startDate: start.toISOString().slice(0, 10),
    endDate: end.toISOString().slice(0, 10),
  };
}

function getWbrDefaultRange() {
  const end = new Date();
  const start = new Date(end);
  start.setDate(end.getDate() - 6);
  return {
    startDate: start.toISOString().slice(0, 10),
    endDate: end.toISOString().slice(0, 10),
  };
}

function formatGeneratorPeriodLabel(deckType, year, quarter, month, wbrStart, wbrEnd) {
  if (deckType === 'WBR') return `${wbrStart} to ${wbrEnd}`;
  if (deckType === 'MBR') {
    return `${MONTH_OPTIONS.find((option) => option.value === month)?.shortLabel || 'Month'} ${year}`;
  }
  return `${quarter} ${year}`;
}

export default function QBRIMSClientDashboardPage() {
  const [searchParams] = useSearchParams();
  const client = searchParams.get('client') || '';

  const initialCustomRange = useMemo(() => getDefaultCustomRange(30), []);
  const currentYear = useMemo(() => new Date().getFullYear(), []);
  const currentQuarter = useMemo(() => getCurrentQuarter(), []);
  const currentMonth = useMemo(() => getCurrentMonth(), []);
  const [windowKey, setWindowKey] = useState('30');
  const [customStartDate, setCustomStartDate] = useState(initialCustomRange.start);
  const [customEndDate, setCustomEndDate] = useState(initialCustomRange.end);

  const [showQbrForm, setShowQbrForm] = useState(false);
  const [deckType, setDeckType] = useState('QBR');
  const [qbrYear, setQbrYear] = useState(currentYear);
  const [qbrQuarter, setQbrQuarter] = useState(`Q${currentQuarter}`);
  const [qbrMonth, setQbrMonth] = useState(currentMonth);
  const defaultWbrRange = useMemo(() => getWbrDefaultRange(), []);
  const [qbrWbrStartDate, setQbrWbrStartDate] = useState(defaultWbrRange.startDate);
  const [qbrWbrEndDate, setQbrWbrEndDate] = useState(defaultWbrRange.endDate);
  const todayIso = useMemo(() => new Date().toISOString().slice(0, 10), []);
  const [qbrLoading, setQbrLoading] = useState(false);
  const [qbrError, setQbrError] = useState('');
  const [qbrResult, setQbrResult] = useState(null);
  const cancelQbrPollRef = useRef(false);

  // Report upload state
  const [patchFile, setPatchFile] = useState(null);
  const [patchLoading, setPatchLoading] = useState(false);
  const [patchData, setPatchData] = useState(null);
  const [patchError, setPatchError] = useState('');
  const patchInputRef = useRef(null);
  const [backupFile, setBackupFile] = useState(null);
  const [backupLoading, setBackupLoading] = useState(false);
  const [backupData, setBackupData] = useState(null);
  const [backupError, setBackupError] = useState('');
  const backupInputRef = useRef(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [priorityRows, setPriorityRows] = useState([]);
  const [teamRows, setTeamRows] = useState([]);
  const [backupRows, setBackupRows] = useState([]);
  const [inventoryData, setInventoryData] = useState(null);
  const [inventoryError, setInventoryError] = useState('');
  const [windowInfo, setWindowInfo] = useState(null);

  const isCustomRangeValid = Boolean(customStartDate && customEndDate) && customStartDate <= customEndDate;
  const qbrYearOptions = useMemo(
    () => Array.from({ length: 5 }, (_, index) => currentYear - index),
    [currentYear]
  );
  const availableQuarterOptions = useMemo(() => {
    if (qbrYear < currentYear) {
      return QUARTER_OPTIONS;
    }
    return QUARTER_OPTIONS.slice(0, currentQuarter);
  }, [qbrYear, currentYear, currentQuarter]);
  const availableMonthOptions = useMemo(() => {
    if (qbrYear < currentYear) {
      return MONTH_OPTIONS;
    }
    return MONTH_OPTIONS.filter((option) => option.value <= currentMonth);
  }, [qbrYear, currentYear, currentMonth]);
  const selectedQbrRange = useMemo(() => {
    if (deckType === 'WBR') return { startDate: qbrWbrStartDate, endDate: qbrWbrEndDate };
    if (deckType === 'MBR') return getMonthDateRange(qbrYear, qbrMonth);
    return getQuarterDateRange(qbrYear, qbrQuarter);
  }, [deckType, qbrYear, qbrQuarter, qbrMonth, qbrWbrStartDate, qbrWbrEndDate]);
  const selectedGeneratorPeriodLabel = useMemo(
    () => formatGeneratorPeriodLabel(deckType, qbrYear, qbrQuarter, qbrMonth, qbrWbrStartDate, qbrWbrEndDate),
    [deckType, qbrYear, qbrQuarter, qbrMonth, qbrWbrStartDate, qbrWbrEndDate]
  );

  useEffect(() => {
    if (!availableQuarterOptions.includes(qbrQuarter)) {
      setQbrQuarter(availableQuarterOptions[availableQuarterOptions.length - 1]);
    }
  }, [availableQuarterOptions, qbrQuarter]);

  useEffect(() => {
    if (!availableMonthOptions.some((option) => option.value === qbrMonth)) {
      setQbrMonth(availableMonthOptions[availableMonthOptions.length - 1]?.value || currentMonth);
    }
  }, [availableMonthOptions, qbrMonth, currentMonth]);

  useEffect(() => {
    setQbrError('');
    setQbrResult(null);
  }, [deckType, qbrYear, qbrQuarter, qbrMonth]);

  const loadHaloDashboard = useCallback(async ({ forceRefresh = false } = {}) => {
    if (!client) return;
    if (windowKey === 'custom' && !isCustomRangeValid) return;

    setLoading(true);
    setError('');

    const payload = {
      client_name: client,
      window: windowKey,
      force_refresh_auth: forceRefresh,
    };
    if (windowKey === 'custom') {
      payload.custom_start_date = customStartDate;
      payload.custom_end_date = customEndDate;
    }

    try {
      const [priorityRes, teamRes, backupRes, inventoryRes] = await Promise.allSettled([
        qbrClient.post('/halopsa/priority-sla-tickets', payload),
        qbrClient.post('/halopsa/team-wise-tickets', payload),
        qbrClient.post('/halopsa/backup-ticket', payload),
        qbrClient.post('/halopsa/inventory-count', {
          client_name: client,
          force_refresh_auth: forceRefresh,
        }),
      ]);

      const criticalFailure = [priorityRes, teamRes, backupRes].find((result) => result.status === 'rejected');
      if (criticalFailure?.status === 'rejected') {
        throw criticalFailure.reason;
      }

      setPriorityRows(normalizeRows(priorityRes.value?.data?.data));
      setTeamRows(normalizeRows(teamRes.value?.data?.data));
      setBackupRows(normalizeRows(backupRes.value?.data?.data));
      setWindowInfo(
        priorityRes.value?.data?.window ||
        teamRes.value?.data?.window ||
        backupRes.value?.data?.window ||
        null
      );

      if (inventoryRes.status === 'fulfilled') {
        setInventoryData(inventoryRes.value?.data?.data || null);
        setInventoryError('');
      } else {
        setInventoryData(null);
        setInventoryError(extractErrorMessage(inventoryRes.reason, 'Unable to fetch HaloPSA inventory count.'));
      }
    } catch (apiError) {
      setError(extractErrorMessage(apiError, 'Unable to fetch HaloPSA dashboard data.'));
      setPriorityRows([]);
      setTeamRows([]);
      setBackupRows([]);
      setInventoryData(null);
      setInventoryError('');
      setWindowInfo(null);
    } finally {
      setLoading(false);
    }
  }, [client, windowKey, customStartDate, customEndDate, isCustomRangeValid]);

  useEffect(() => {
    void loadHaloDashboard({ forceRefresh: false });
  }, [loadHaloDashboard]);

  useEffect(() => () => { cancelQbrPollRef.current = true; }, []);

  // Reset uploaded files when period selection changes
  useEffect(() => {
    setPatchFile(null);
    setPatchData(null);
    setPatchError('');
    setBackupFile(null);
    setBackupData(null);
    setBackupError('');
    if (patchInputRef.current) patchInputRef.current.value = '';
    if (backupInputRef.current) backupInputRef.current.value = '';
  }, [deckType, qbrYear, qbrQuarter, qbrMonth]);

  const handlePatchFileChange = useCallback(async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setPatchFile(file);
    setPatchLoading(true);
    setPatchData(null);
    setPatchError('');
    const formData = new FormData();
    formData.append('file', file);
    try {
      const response = await qbrClient.post('/extract/patch-compliance-upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setPatchData(response?.data?.data || null);
    } catch (err) {
      setPatchError(extractErrorMessage(err, 'Failed to extract patch compliance data.'));
    } finally {
      setPatchLoading(false);
    }
  }, []);

  const handleBackupFileChange = useCallback(async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setBackupFile(file);
    setBackupLoading(true);
    setBackupData(null);
    setBackupError('');
    const formData = new FormData();
    formData.append('file', file);
    try {
      const response = await qbrClient.post('/extract/backup-report-upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setBackupData(response?.data?.data || null);
    } catch (err) {
      setBackupError(extractErrorMessage(err, 'Failed to extract backup report data.'));
    } finally {
      setBackupLoading(false);
    }
  }, []);

  const handleClearPatch = useCallback(() => {
    setPatchFile(null);
    setPatchData(null);
    setPatchError('');
    if (patchInputRef.current) patchInputRef.current.value = '';
  }, []);

  const handleClearBackup = useCallback(() => {
    setBackupFile(null);
    setBackupData(null);
    setBackupError('');
    if (backupInputRef.current) backupInputRef.current.value = '';
  }, []);

  const handleGenerateQbr = useCallback(async () => {
    if (!client) return;

    cancelQbrPollRef.current = false;
    setQbrLoading(true);
    setQbrError('');
    setQbrResult(null);

    try {
      const payload = { client_name: client, deck_type: deckType };
      if (deckType === 'QBR') {
        payload.year = qbrYear;
        payload.quarter = qbrQuarter;
      } else if (deckType === 'MBR') {
        payload.year = qbrYear;
        payload.month = qbrMonth;
      } else {
        payload.custom_start_date = qbrWbrStartDate;
        payload.custom_end_date = qbrWbrEndDate;
      }
      if (patchData) payload.patch_data_override = patchData;
      if (backupData) payload.backup_insights_override = backupData;
      const response = await qbrClient.post('/sharepoint/generate-qbr-assets', payload);
      const initData = response?.data;
      const genId = initData?.generationId;
      if (!genId) {
        setQbrError(`Unable to start ${deckType} deck generation. Please try again.`);
        return;
      }
      for (let attempt = 0; attempt < 120; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 10000));
        if (cancelQbrPollRef.current) return;
        const pollResp = await qbrClient.get(`/gamma/generations/${genId}`);
        const status = String(pollResp?.data?.status || '').toLowerCase();
        if (status === 'completed' || status === 'done') {
          setQbrResult({ ...initData, generationComplete: true });
          return;
        }
        if (status === 'failed' || status === 'error') {
          setQbrError(pollResp?.data?.last_error || `${deckType} deck generation failed. Please try again.`);
          return;
        }
        if (status === 'timeout') {
          setQbrError(`${deckType} deck generation timed out. Please try again.`);
          return;
        }
      }
      setQbrError('Generation is taking longer than expected. Please try again or check SharePoint directly.');
    } catch (apiError) {
      setQbrError(extractErrorMessage(apiError, `Unable to generate the ${deckType} deck.`));
    } finally {
      setQbrLoading(false);
    }
  }, [client, deckType, qbrYear, qbrQuarter, qbrMonth, qbrWbrStartDate, qbrWbrEndDate, patchData, backupData]);

  const prioritySummary = useMemo(() => {
    const previousTotal = priorityRows.reduce(
      (sum, row) => sum + getComparableNumber(row?.previousQuarterTotalTickets),
      0
    );
    const currentTotal = priorityRows.reduce(
      (sum, row) => sum + getComparableNumber(row?.currentQuarterTotalTickets),
      0
    );
    return { previousTotal, currentTotal };
  }, [priorityRows]);
  const inventoryRows = useMemo(
    () => (Array.isArray(inventoryData?.rows) ? inventoryData.rows : []),
    [inventoryData]
  );

  const responsePriorityRows = useMemo(
    () =>
      priorityRows
        .filter((row) => normalizeSlaType(row?.SLAType) === 'response')
        .sort((a, b) => getComparableNumber(a?.Priority) - getComparableNumber(b?.Priority)),
    [priorityRows]
  );

  const resolutionPriorityRows = useMemo(
    () =>
      priorityRows
        .filter((row) => normalizeSlaType(row?.SLAType) === 'resolution')
        .sort((a, b) => getComparableNumber(a?.Priority) - getComparableNumber(b?.Priority)),
    [priorityRows]
  );

  const effectiveWindow = useMemo(
    () => windowInfo || computeFallbackWindow(windowKey, customStartDate, customEndDate),
    [windowInfo, windowKey, customStartDate, customEndDate]
  );
  const currentWindowLabel = `${effectiveWindow.current_start} to ${effectiveWindow.current_end}`;
  const previousWindowLabel = `${effectiveWindow.previous_start} to ${effectiveWindow.previous_end}`;

  const priorityComparisonData = useMemo(
    () =>
      priorityRows.map((row) => ({
        label: `P${row?.Priority || '-'} ${row?.SLAType || ''}`.trim(),
        previous: getComparableNumber(row?.PreviousQtrCount),
        current: getComparableNumber(row?.CurrentQuarterCount),
      })),
    [priorityRows]
  );

  const teamComparisonData = useMemo(
    () =>
      teamRows.map((row) => ({
        team: row?.team || 'Unknown',
        previous: getComparableNumber(row?.ticket_count_previous),
        current: getComparableNumber(row?.ticket_count_current),
      })),
    [teamRows]
  );

  const slaDistributionData = useMemo(() => {
    const totals = new Map();
    for (const row of priorityRows) {
      const key = row?.SLAType || 'Unknown';
      totals.set(key, (totals.get(key) || 0) + getComparableNumber(row?.CurrentQuarterCount));
    }
    return Array.from(totals.entries()).map(([name, value]) => ({ name, value }));
  }, [priorityRows]);

  const backupCategoryData = useMemo(() => {
    const totals = new Map();
    for (const row of backupRows) {
      const key = summarizeBackupCategory(row?.symptom);
      totals.set(key, (totals.get(key) || 0) + 1);
    }
    return Array.from(totals.entries()).map(([name, value]) => ({ name, value }));
  }, [backupRows]);

  if (!client) {
    return (
      <div className="p-8 pb-20 max-w-7xl mx-auto">
        <div className="glass-panel p-8 text-center">
          <h1 className="text-2xl font-semibold text-text-primary">Client Not Selected</h1>
          <p className="text-text-secondary mt-2">Please select a client from the IMS tab first.</p>
          <Link to="/agents/agent-digital-qbr?environment=IMS" className="btn btn-glass mt-6">
            Back to IMS Dashboard
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-text-muted">IMS Dashboard</p>
          <h1 className="text-3xl md:text-4xl font-semibold tracking-tight text-text-primary">{client}</h1>
          <p className="mt-1 text-sm text-text-secondary">HaloPSA ticket insights with selectable date windows.</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="button"
            className="btn btn-primary px-4 py-2"
            onClick={() => setShowQbrForm((prev) => !prev)}
          >
            Open QBR Generator
          </button>
          <Link to="/agents/agent-digital-qbr?environment=IMS" className="btn btn-glass px-4 py-2">
            Back to IMS Dashboard
          </Link>
        </div>
      </header>

      <section className="glass-panel p-5 mb-6">
        <div className="flex flex-wrap items-center gap-2">
          {WINDOW_OPTIONS.map((option) => {
            const active = windowKey === option;
            const label = option === 'custom' ? 'Custom' : `Last ${option} Days`;
            return (
              <button
                key={option}
                type="button"
                className={`btn px-4 py-2 ${active ? 'btn-primary' : 'btn-glass'}`}
                onClick={() => {
                  setLoading(true);
                  setWindowKey(option);
                }}
              >
                {label}
              </button>
            );
          })}
        </div>

        {windowKey === 'custom' && (
          <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="flex flex-col gap-1">
              <label htmlFor="halo-custom-start" className="text-xs uppercase tracking-wide text-text-muted">
                Custom Start Date
              </label>
              <input
                id="halo-custom-start"
                type="date"
                value={customStartDate}
                onChange={(event) => setCustomStartDate(event.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="halo-custom-end" className="text-xs uppercase tracking-wide text-text-muted">
                Custom End Date
              </label>
              <input
                id="halo-custom-end"
                type="date"
                value={customEndDate}
                onChange={(event) => setCustomEndDate(event.target.value)}
              />
            </div>
          </div>
        )}

        {windowKey === 'custom' && !isCustomRangeValid && (
          <p className="mt-3 text-sm text-red-400">Custom end date must be on or after custom start date.</p>
        )}

        <div className="mt-4">
          <button
            type="button"
            className="btn btn-primary px-5 py-2"
            disabled={loading || (windowKey === 'custom' && !isCustomRangeValid)}
            onClick={() => {
              void loadHaloDashboard({ forceRefresh: true });
            }}
          >
            {loading ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Loading...
              </>
            ) : (
              'Refresh Dashboard'
            )}
          </button>
        </div>

        {error && (
          <p className="mt-3 text-sm text-red-400">{error}</p>
        )}

      </section>

      {showQbrForm && (
        <section className="glass-panel p-5 mb-6">
          <h2 className="text-lg font-semibold text-text-primary">Generate Deck for {client}</h2>
          <p className="text-xs text-text-muted mt-1">
            Select the deck type and reporting period. QBR uses year and quarter. MBR uses year and month. WBR uses a custom date range.
          </p>

          <div className="mt-4">
            <p className="text-xs uppercase tracking-wide text-text-muted">Deck Type</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {DECK_TYPE_OPTIONS.map((option) => {
                const active = deckType === option;
                return (
                  <button
                    key={option}
                    type="button"
                    className={`btn px-4 py-2 ${active ? 'btn-primary' : 'btn-glass'}`}
                    onClick={() => setDeckType(option)}
                  >
                    {option === 'WBR' ? 'WBR & BiWBR' : option}
                  </button>
                );
              })}
            </div>
          </div>

          {deckType === 'WBR' ? (
            <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="flex flex-col gap-1">
                <label htmlFor="ims-qbr-wbr-start" className="text-xs uppercase tracking-wide text-text-muted">
                  Start Date
                </label>
                <input
                  id="ims-qbr-wbr-start"
                  type="date"
                  value={qbrWbrStartDate}
                  max={qbrWbrEndDate || todayIso}
                  onChange={(event) => setQbrWbrStartDate(event.target.value)}
                />
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="ims-qbr-wbr-end" className="text-xs uppercase tracking-wide text-text-muted">
                  End Date
                </label>
                <input
                  id="ims-qbr-wbr-end"
                  type="date"
                  value={qbrWbrEndDate}
                  min={qbrWbrStartDate}
                  max={todayIso}
                  onChange={(event) => setQbrWbrEndDate(event.target.value)}
                />
              </div>
            </div>
          ) : (
            <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="flex flex-col gap-1">
                <label htmlFor="ims-qbr-year" className="text-xs uppercase tracking-wide text-text-muted">
                  Year
                </label>
                <select
                  id="ims-qbr-year"
                  value={qbrYear}
                  onChange={(event) => setQbrYear(Number(event.target.value))}
                >
                  {qbrYearOptions.map((year) => (
                    <option key={year} value={year}>
                      {year}
                    </option>
                  ))}
                </select>
              </div>
              {deckType === 'QBR' ? (
                <div className="flex flex-col gap-1">
                  <label htmlFor="ims-qbr-quarter" className="text-xs uppercase tracking-wide text-text-muted">
                    Quarter
                  </label>
                  <select
                    id="ims-qbr-quarter"
                    value={qbrQuarter}
                    onChange={(event) => setQbrQuarter(event.target.value)}
                  >
                    {availableQuarterOptions.map((quarter) => (
                      <option key={quarter} value={quarter}>
                        {quarter}
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <div className="flex flex-col gap-1">
                  <label htmlFor="ims-qbr-month" className="text-xs uppercase tracking-wide text-text-muted">
                    Month
                  </label>
                  <select
                    id="ims-qbr-month"
                    value={qbrMonth}
                    onChange={(event) => setQbrMonth(Number(event.target.value))}
                  >
                    {availableMonthOptions.map((month) => (
                      <option key={month.value} value={month.value}>
                        {month.label}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          )}

          <p className="mt-3 text-sm text-text-secondary">
            {deckType}: {selectedGeneratorPeriodLabel}
            {deckType !== 'WBR' && (
              <>
                <br />
                Period: {selectedQbrRange.startDate} to {selectedQbrRange.endDate}
              </>
            )}
          </p>

          {/* ── Report Uploads ── */}
          <div className="mt-6 border-t border-white/10 pt-5">
            <p className="text-xs uppercase tracking-wide text-text-muted mb-1">Optional Report Uploads</p>
            <p className="text-xs text-text-muted mb-4">
              Upload reports to extract data before generating. If omitted, the system fetches them from SharePoint.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">

              {/* Patch Compliance */}
              <div>
                <p className="text-sm font-medium text-text-primary mb-1">Patch Compliance Report</p>
                <p className="text-xs text-text-muted mb-2">PDF format</p>
                <div className="flex items-center gap-2">
                  <label className={`btn btn-glass px-3 py-2 cursor-pointer flex items-center gap-2 text-sm ${patchLoading ? 'opacity-60 pointer-events-none' : ''}`}>
                    {patchLoading ? (
                      <><Loader2 size={13} className="animate-spin" /> Extracting…</>
                    ) : patchData ? (
                      <><CheckCircle2 size={13} className="text-teal-400" /> {patchFile?.name}</>
                    ) : (
                      <><Upload size={13} /> Choose PDF</>
                    )}
                    <input ref={patchInputRef} type="file" accept=".pdf" className="hidden" onChange={handlePatchFileChange} disabled={patchLoading} />
                  </label>
                  {(patchFile || patchData) && !patchLoading && (
                    <button type="button" onClick={handleClearPatch} className="btn btn-glass p-2" title="Remove">
                      <X size={13} />
                    </button>
                  )}
                </div>
                {patchError && <p className="mt-2 text-xs text-red-400">{patchError}</p>}
                {patchData && (
                  <div className="mt-3 rounded-lg border border-teal-500/30 bg-teal-500/10 p-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-teal-300 mb-2">Patch Compliance — Extracted</p>
                    <div className="grid grid-cols-3 gap-2 mb-2">
                      <div className="text-center">
                        <p className="text-lg font-bold text-teal-300">
                          {patchData.total_devices > 0 ? Math.round((patchData.compliant_count / patchData.total_devices) * 100) : 0}%
                        </p>
                        <p className="text-xs text-text-muted">Compliance</p>
                      </div>
                      <div className="text-center">
                        <p className="text-lg font-bold text-text-primary">{patchData.compliant_count ?? '—'}</p>
                        <p className="text-xs text-text-muted">Compliant</p>
                      </div>
                      <div className="text-center">
                        <p className="text-lg font-bold text-text-primary">{patchData.missing_count ?? '—'}</p>
                        <p className="text-xs text-text-muted">Non-Compliant</p>
                      </div>
                    </div>
                    {patchData.breakdown && (
                      <div className="space-y-1 border-t border-teal-500/20 pt-2">
                        {Object.entries(patchData.breakdown).map(([key, val]) => (
                          <div key={key} className="flex justify-between text-xs">
                            <span className="text-text-muted capitalize">{key.replace(/_/g, ' ')}</span>
                            <span className="font-medium text-text-primary">{val}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Backup Report */}
              <div>
                <p className="text-sm font-medium text-text-primary mb-1">Backup Report</p>
                <p className="text-xs text-text-muted mb-2">Excel format (.xlsx)</p>
                <div className="flex items-center gap-2">
                  <label className={`btn btn-glass px-3 py-2 cursor-pointer flex items-center gap-2 text-sm ${backupLoading ? 'opacity-60 pointer-events-none' : ''}`}>
                    {backupLoading ? (
                      <><Loader2 size={13} className="animate-spin" /> Extracting…</>
                    ) : backupData ? (
                      <><CheckCircle2 size={13} className="text-blue-400" /> {backupFile?.name}</>
                    ) : (
                      <><Upload size={13} /> Choose Excel</>
                    )}
                    <input ref={backupInputRef} type="file" accept=".xlsx,.xls" className="hidden" onChange={handleBackupFileChange} disabled={backupLoading} />
                  </label>
                  {(backupFile || backupData) && !backupLoading && (
                    <button type="button" onClick={handleClearBackup} className="btn btn-glass p-2" title="Remove">
                      <X size={13} />
                    </button>
                  )}
                </div>
                {backupError && <p className="mt-2 text-xs text-red-400">{backupError}</p>}
                {backupData && (
                  <div className="mt-3 rounded-lg border border-blue-500/30 bg-blue-500/10 p-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-blue-300 mb-2">Backup Health — Extracted</p>
                    <div className="grid grid-cols-3 gap-2 mb-2">
                      <div className="text-center">
                        <p className="text-lg font-bold text-blue-300">{backupData.success_rate != null ? `${backupData.success_rate}%` : '—'}</p>
                        <p className="text-xs text-text-muted">Success Rate</p>
                      </div>
                      <div className="text-center">
                        <p className="text-lg font-bold text-text-primary">{backupData.successful_backups ?? '—'}</p>
                        <p className="text-xs text-text-muted">Successful</p>
                      </div>
                      <div className="text-center">
                        <p className="text-lg font-bold text-text-primary">{backupData.failed_backups ?? '—'}</p>
                        <p className="text-xs text-text-muted">Failed</p>
                      </div>
                    </div>
                    {Array.isArray(backupData.company_rows) && backupData.company_rows.length > 0 && (
                      <div className="border-t border-blue-500/20 pt-2 max-h-28 overflow-y-auto space-y-1">
                        {backupData.company_rows.map((row, i) => (
                          <div key={i} className="flex justify-between text-xs gap-2">
                            <span className="text-text-secondary truncate">{row.company_name}</span>
                            <span className="shrink-0">
                              <span className="text-green-400">{row.success}✓</span>{' '}
                              <span className="text-red-400">{row.failed}✗</span>
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

            </div>
          </div>

          <div className="mt-5">
            <button
              type="button"
              className="btn btn-primary px-5 py-2"
              disabled={qbrLoading || patchLoading || backupLoading}
              onClick={() => {
                void handleGenerateQbr();
              }}
            >
              {qbrLoading ? (
                <>
                  <Loader2 size={14} className="animate-spin" />
                  Generating...
                </>
              ) : (patchLoading || backupLoading) ? (
                <>
                  <Loader2 size={14} className="animate-spin" />
                  Extracting reports…
                </>
              ) : (
                `Generate ${deckType}`
              )}
            </button>
          </div>

          {qbrError && (
            <p className="mt-3 text-sm text-red-400">{qbrError}</p>
          )}

          {qbrResult && (
            <div className="mt-4">
              {qbrResult.generationComplete && (
                <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-5 shadow-sm mb-4">
                  <h4 className="text-emerald-300 font-semibold text-lg">
                    {qbrResult?.request?.deck_type || deckType} Deck Generated
                  </h4>
                  <p className="mt-3 text-sm text-text-secondary">
                    The deck has been successfully created and stored in the designated client folder on SharePoint.
                  </p>
                  <p className="mt-2 text-xs text-text-muted">
                    Period: {qbrResult?.request?.review_period_label || selectedGeneratorPeriodLabel}
                  </p>
                  {Array.isArray(qbrResult?.halo_data?.warnings) && qbrResult.halo_data.warnings.length > 0 && (
                    <div className="mt-3 space-y-1">
                      {qbrResult.halo_data.warnings.map((warning, index) => (
                        <p key={`halo-warning-${index}`} className="text-xs text-amber-300">
                          {warning}
                        </p>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {(qbrResult.patch_data || qbrResult.backup_insights) && (
                <div className="mt-6 pt-6 border-t border-emerald-500/20 grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {qbrResult.patch_data && !qbrResult.patch_data.error && (
                    <div className="rounded-xl border border-glass-border/70 bg-background-secondary/80 p-5 shadow-sm flex flex-col h-full min-h-[300px]">
                      <h4 className="text-brand font-semibold text-lg border-b border-glass-border pb-2 mb-3">Patch Management Insights</h4>
                      <div className="mt-2 text-sm text-text-primary space-y-3 leading-relaxed flex-1">
                        <p className="text-text-secondary italic">"{qbrResult.patch_data.summary}"</p>

                        {qbrResult.patch_data.compliant_count !== undefined && qbrResult.patch_data.missing_count !== undefined ? (
                          <div className="h-48 mt-4">
                            <ResponsiveContainer width="100%" height="100%">
                              <PieChart>
                                <Pie
                                  data={[
                                    { name: 'Compliant', value: qbrResult.patch_data.compliant_count },
                                    { name: 'Missing', value: qbrResult.patch_data.missing_count }
                                  ]}
                                  dataKey="value"
                                  innerRadius={45}
                                  outerRadius={70}
                                >
                                  <Cell fill="#10b981" />
                                  <Cell fill="#ef4444" />
                                </Pie>
                                <Tooltip
                                  contentStyle={{ backgroundColor: 'var(--color-bg-secondary)', border: '1px solid var(--color-glass-border-val)' }}
                                />
                                <Legend />
                              </PieChart>
                            </ResponsiveContainer>
                          </div>
                        ) : (
                          <div className="bg-background/40 p-3 rounded-lg border border-glass-border mt-4">
                            <p className="font-medium">Compliance Details</p>
                            <p className="text-text-secondary mt-1">{qbrResult.patch_data.compliance_details}</p>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                  {qbrResult.patch_data?.error && (
                    <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-5 shadow-sm text-red-400 text-sm">
                      Error processing patch data: {qbrResult.patch_data.error}
                    </div>
                  )}

                  {qbrResult.backup_insights && !qbrResult.backup_insights.error && (
                    <div className="rounded-xl border border-glass-border/70 bg-background-secondary/80 p-5 shadow-sm flex flex-col h-full min-h-[300px]">
                      <h4 className="text-brand font-semibold text-lg border-b border-glass-border pb-2 mb-3">Backup Verification</h4>
                      <div className="mt-2 text-sm text-text-primary space-y-3 flex-1">
                        <p className="text-text-secondary italic">"{qbrResult.backup_insights.summary}"</p>

                        <div className="flex flex-col sm:flex-row gap-4 mt-4 h-48 items-center justify-between">
                          {qbrResult.backup_insights.successful_backups !== undefined && qbrResult.backup_insights.failed_backups !== undefined && (
                            <div className="flex-1 w-full h-full">
                              <ResponsiveContainer width="100%" height="100%">
                                <PieChart>
                                  <Pie
                                    data={[
                                      { name: 'Success', value: qbrResult.backup_insights.successful_backups },
                                      { name: 'Failed', value: qbrResult.backup_insights.failed_backups }
                                    ]}
                                    dataKey="value"
                                    innerRadius={45}
                                    outerRadius={70}
                                  >
                                    <Cell fill="#10b981" />
                                    <Cell fill="#ef4444" />
                                  </Pie>
                                  <Tooltip
                                    contentStyle={{ backgroundColor: 'var(--color-bg-secondary)', border: '1px solid var(--color-glass-border-val)' }}
                                  />
                                  <Legend />
                                </PieChart>
                              </ResponsiveContainer>
                            </div>
                          )}

                          {qbrResult.backup_insights.success_rate && (
                            <div className="flex flex-col justify-center min-w-[120px]">
                              <div className="p-4 bg-brand/10 border border-brand/20 rounded-xl text-center shadow-inner">
                                <p className="text-[10px] text-brand uppercase tracking-wider font-semibold">Success Rate</p>
                                <p className="text-3xl font-bold mt-2 text-text-primary">{qbrResult.backup_insights.success_rate}%</p>
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  )}
                  {qbrResult.backup_insights?.error && (
                    <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-5 shadow-sm text-red-400 text-sm">
                      Error processing backup data: {qbrResult.backup_insights.error}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {loading ? (
        <section className="glass-panel p-12 text-center">
          <div className="inline-flex items-center gap-3 text-text-secondary">
            <Loader2 size={18} className="animate-spin text-brand" />
            <span>Loading BI dashboard data...</span>
          </div>
          <p className="text-xs text-text-muted mt-3">
            Current window: {currentWindowLabel}
          </p>
        </section>
      ) : (
        <>
          <section className="grid grid-cols-1 xl:grid-cols-2 gap-6 mb-6">
            <div className="glass-panel p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-text-primary">Priority SLA Comparison</h2>
                  <p className="text-xs text-text-muted">Previous vs current period by priority and SLA type</p>
                </div>
                <p className="text-xs text-text-secondary text-right">
                  Current: {currentWindowLabel}
                  <br />
                  Previous: {previousWindowLabel}
                </p>
              </div>
              <div className="h-72 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={priorityComparisonData} margin={{ top: 4, right: 16, left: 0, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--color-glass-border-val)" />
                    <XAxis dataKey="label" tick={{ fill: 'var(--color-text-muted)', fontSize: 10 }} interval={0} angle={-15} textAnchor="end" height={70} />
                    <YAxis tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-secondary)',
                        border: '1px solid var(--color-glass-border-val)',
                        color: 'var(--color-text-main)',
                      }}
                    />
                    <Legend />
                    <Bar dataKey="previous" name="Previous" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="current" name="Current" fill="var(--color-brand-main)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="glass-panel p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-text-primary">Team Wise Ticket Comparison</h2>
                  <p className="text-xs text-text-muted">Current and previous ticket counts by team</p>
                </div>
                <p className="text-xs text-text-secondary text-right">
                  Current: {currentWindowLabel}
                  <br />
                  Previous: {previousWindowLabel}
                </p>
              </div>
              <div className="h-72 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={teamComparisonData} layout="vertical" margin={{ top: 4, right: 16, left: 12, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--color-glass-border-val)" />
                    <XAxis type="number" tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <YAxis dataKey="team" type="category" width={150} tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-secondary)',
                        border: '1px solid var(--color-glass-border-val)',
                        color: 'var(--color-text-main)',
                      }}
                    />
                    <Legend />
                    <Bar dataKey="previous" name="Previous" fill="#94a3b8" radius={[0, 4, 4, 0]} />
                    <Bar dataKey="current" name="Current" fill="var(--color-brand-main)" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="glass-panel p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-text-primary">Current SLA Distribution</h2>
                  <p className="text-xs text-text-muted">Share of current SLA counts by SLA type</p>
                </div>
                <p className="text-xs text-text-secondary text-right">Current: {currentWindowLabel}</p>
              </div>
              <div className="h-72 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={slaDistributionData} dataKey="value" nameKey="name" innerRadius={60} outerRadius={95}>
                      {slaDistributionData.map((row, idx) => (
                        <Cell key={row.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-secondary)',
                        border: '1px solid var(--color-glass-border-val)',
                        color: 'var(--color-text-main)',
                      }}
                    />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="glass-panel p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-text-primary">Backup Ticket Categories</h2>
                  <p className="text-xs text-text-muted">Categorized by symptom text in backup tickets</p>
                </div>
                <p className="text-xs text-text-secondary text-right">Current: {currentWindowLabel}</p>
              </div>
              <div className="h-72 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={backupCategoryData} dataKey="value" nameKey="name" innerRadius={60} outerRadius={95}>
                      {backupCategoryData.map((row, idx) => (
                        <Cell key={row.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-secondary)',
                        border: '1px solid var(--color-glass-border-val)',
                        color: 'var(--color-text-main)',
                      }}
                    />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </section>

          <section className="glass-panel p-5 mb-6">
            <h2 className="text-lg font-semibold text-text-primary">Priority SLA Tickets</h2>
            <p className="text-xs text-text-muted mb-4">
              Previous total: {prioritySummary.previousTotal} | Current total: {prioritySummary.currentTotal}
            </p>
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <div>
                <h3 className="text-base font-semibold text-text-primary mb-3">Response SLA (Priority 1 to 4)</h3>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                        <th className="px-3 py-2">Priority</th>
                        <th className="px-3 py-2">Client</th>
                        <th className="px-3 py-2">Previous Count</th>
                        <th className="px-3 py-2">Current Count</th>
                        <th className="px-3 py-2">Prev Total Tickets</th>
                        <th className="px-3 py-2">Current Total Tickets</th>
                      </tr>
                    </thead>
                    <tbody>
                      {responsePriorityRows.map((row, index) => (
                        <tr key={`priority-response-${index}`} className="border-b border-glass-border/60">
                          <td className="px-3 py-2 text-text-primary">{row?.Priority ?? '-'}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.client_name ?? client}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.PreviousQtrCount ?? 0}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.CurrentQuarterCount ?? 0}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.previousQuarterTotalTickets ?? 0}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.currentQuarterTotalTickets ?? 0}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!responsePriorityRows.length && (
                    <p className="text-sm text-text-muted py-4">No Response SLA rows available for this window.</p>
                  )}
                </div>
              </div>

              <div>
                <h3 className="text-base font-semibold text-text-primary mb-3">Resolution SLA (Priority 1 to 4)</h3>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                        <th className="px-3 py-2">Priority</th>
                        <th className="px-3 py-2">Client</th>
                        <th className="px-3 py-2">Previous Count</th>
                        <th className="px-3 py-2">Current Count</th>
                        <th className="px-3 py-2">Prev Total Tickets</th>
                        <th className="px-3 py-2">Current Total Tickets</th>
                      </tr>
                    </thead>
                    <tbody>
                      {resolutionPriorityRows.map((row, index) => (
                        <tr key={`priority-resolution-${index}`} className="border-b border-glass-border/60">
                          <td className="px-3 py-2 text-text-primary">{row?.Priority ?? '-'}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.client_name ?? client}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.PreviousQtrCount ?? 0}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.CurrentQuarterCount ?? 0}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.previousQuarterTotalTickets ?? 0}</td>
                          <td className="px-3 py-2 text-text-secondary">{row?.currentQuarterTotalTickets ?? 0}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!resolutionPriorityRows.length && (
                    <p className="text-sm text-text-muted py-4">No Resolution SLA rows available for this window.</p>
                  )}
                </div>
              </div>
            </div>
            {!priorityRows.length && (
              <p className="text-sm text-text-muted pt-4">No priority SLA rows available for this window.</p>
            )}
          </section>

          <section className="glass-panel p-5 mb-6">
            <h2 className="text-lg font-semibold text-text-primary">Team Wise Tickets</h2>
            <div className="overflow-x-auto mt-3">
              <table className="min-w-full text-sm">
                <thead>
                  <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                    <th className="px-3 py-2">Team</th>
                    <th className="px-3 py-2">Client</th>
                    <th className="px-3 py-2">Ticket Count (Current)</th>
                    <th className="px-3 py-2">Ticket Count (Previous)</th>
                  </tr>
                </thead>
                <tbody>
                  {teamRows.map((row, index) => (
                    <tr key={`team-${index}`} className="border-b border-glass-border/60">
                      <td className="px-3 py-2 text-text-primary">{row?.team ?? '-'}</td>
                      <td className="px-3 py-2 text-text-secondary">{row?.aareadesc ?? client}</td>
                      <td className="px-3 py-2 text-text-secondary">{row?.ticket_count_current ?? 0}</td>
                      <td className="px-3 py-2 text-text-secondary">{row?.ticket_count_previous ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!teamRows.length && (
                <p className="text-sm text-text-muted py-4">No team-wise rows available for this window.</p>
              )}
            </div>
          </section>

          <section className="glass-panel p-5 mb-6">
            <h2 className="text-lg font-semibold text-text-primary">Backup Tickets</h2>
            <div className="overflow-x-auto mt-3">
              <table className="min-w-full text-sm">
                <thead>
                  <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                    <th className="px-3 py-2">Fault ID</th>
                    <th className="px-3 py-2">Symptom</th>
                  </tr>
                </thead>
                <tbody>
                  {backupRows.map((row, index) => (
                    <tr key={`backup-${index}`} className="border-b border-glass-border/60">
                      <td className="px-3 py-2 text-text-primary">{row?.faultid ?? '-'}</td>
                      <td className="px-3 py-2 text-text-secondary">{row?.symptom ?? '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!backupRows.length && (
                <p className="text-sm text-text-muted py-4">No backup ticket rows available for this window.</p>
              )}
            </div>
          </section>

          <section className="glass-panel p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-text-primary">Inventory True-up</h2>
                <p className="text-xs text-text-muted">
                  Full device inventory detail from the HaloPSA inventory report.
                </p>
              </div>
              <p className="text-xs text-text-secondary text-right">
                Rows: {inventoryData?.row_count ?? 0}
                <br />
                Devices: {formatMetricValue(inventoryData?.inventory_count)}
              </p>
            </div>

            {inventoryError && (
              <p className="mt-3 text-sm text-red-400">{inventoryError}</p>
            )}

            <div className="overflow-x-auto mt-4 rounded-xl border border-glass-border/70">
              <table className="min-w-full text-sm">
                <thead>
                  <tr style={{ backgroundColor: 'var(--color-brand-main)' }}>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-white">MSP-Client</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-white">Asset Type Name (Asset Type)</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-white">Asset Type ID (Asset Type)</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-white">Device Count</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-white">Client Name</th>
                  </tr>
                </thead>
                <tbody>
                  {inventoryRows.map((row, index) => (
                    <tr
                      key={`inventory-${index}`}
                      className="border-b border-glass-border/60 bg-background-secondary/70"
                    >
                      <td className="px-4 py-3 text-text-primary">{getInventoryCell(row, 'MSP-Client')}</td>
                      <td className="px-4 py-3 text-text-secondary">{getInventoryCell(row, 'Asset Type Name (Asset Type)')}</td>
                      <td className="px-4 py-3 text-text-secondary">{getInventoryCell(row, 'Asset Type ID (Asset Type)')}</td>
                      <td className="px-4 py-3 text-text-secondary">{getInventoryCell(row, 'Device Count', '0')}</td>
                      <td className="px-4 py-3 text-text-secondary">{getInventoryCell(row, 'Client Name', client)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!inventoryRows.length && !inventoryError && (
                <p className="px-4 py-4 text-sm text-text-muted">No inventory true-up rows available for this client.</p>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
