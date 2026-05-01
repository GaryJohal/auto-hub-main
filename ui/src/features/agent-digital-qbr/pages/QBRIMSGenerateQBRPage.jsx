import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Loader2, Upload, X } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';

const qbrClient = createAgentClient('agent-digital-qbr');
const DECK_TYPE_OPTIONS = ['QBR', 'MBR', 'WBR'];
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

function PatchCompliancePreview({ data }) {
  const total = data.total_devices || (data.compliant_count + data.missing_count) || 0;
  const pct = total > 0 ? Math.round((data.compliant_count / total) * 100) : 0;
  const breakdown = data.breakdown || {};

  return (
    <div className="mt-3 rounded-lg border border-teal-500/30 bg-teal-500/10 p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-teal-300 mb-3">
        Patch Compliance — Extracted Data
      </p>
      <div className="grid grid-cols-3 gap-3 mb-3">
        <div className="text-center">
          <p className="text-xl font-bold text-teal-300">{pct}%</p>
          <p className="text-xs text-text-muted">Compliance</p>
        </div>
        <div className="text-center">
          <p className="text-xl font-bold text-text-primary">{data.compliant_count ?? '—'}</p>
          <p className="text-xs text-text-muted">Compliant</p>
        </div>
        <div className="text-center">
          <p className="text-xl font-bold text-text-primary">{data.missing_count ?? '—'}</p>
          <p className="text-xs text-text-muted">Non-Compliant</p>
        </div>
      </div>
      {Object.keys(breakdown).length > 0 && (
        <div className="space-y-1 border-t border-teal-500/20 pt-3">
          {Object.entries(breakdown).map(([key, val]) => (
            <div key={key} className="flex justify-between text-xs">
              <span className="text-text-muted capitalize">{key.replace(/_/g, ' ')}</span>
              <span className="font-medium text-text-primary">{val}</span>
            </div>
          ))}
        </div>
      )}
      {data.summary && (
        <p className="mt-3 text-xs text-text-secondary border-t border-teal-500/20 pt-3">{data.summary}</p>
      )}
    </div>
  );
}

function BackupHealthPreview({ data }) {
  const companyRows = Array.isArray(data.company_rows) ? data.company_rows : [];

  return (
    <div className="mt-3 rounded-lg border border-blue-500/30 bg-blue-500/10 p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-blue-300 mb-3">
        Backup Health — Extracted Data
      </p>
      <div className="grid grid-cols-3 gap-3 mb-3">
        <div className="text-center">
          <p className="text-xl font-bold text-blue-300">{data.success_rate != null ? `${data.success_rate}%` : '—'}</p>
          <p className="text-xs text-text-muted">Success Rate</p>
        </div>
        <div className="text-center">
          <p className="text-xl font-bold text-text-primary">{data.successful_backups ?? '—'}</p>
          <p className="text-xs text-text-muted">Successful</p>
        </div>
        <div className="text-center">
          <p className="text-xl font-bold text-text-primary">{data.failed_backups ?? '—'}</p>
          <p className="text-xs text-text-muted">Failed</p>
        </div>
      </div>
      {companyRows.length > 0 && (
        <div className="border-t border-blue-500/20 pt-3">
          <p className="text-xs font-medium text-text-muted mb-2">By Company</p>
          <div className="space-y-1 max-h-36 overflow-y-auto pr-1">
            {companyRows.map((row, i) => (
              <div key={i} className="flex justify-between text-xs gap-2">
                <span className="text-text-secondary truncate">{row.company_name}</span>
                <span className="text-text-muted shrink-0">
                  <span className="text-green-400">{row.success}✓</span>
                  {' '}
                  <span className="text-red-400">{row.failed}✗</span>
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
      {data.summary && (
        <p className="mt-3 text-xs text-text-secondary border-t border-blue-500/20 pt-3">{data.summary}</p>
      )}
    </div>
  );
}

export default function QBRIMSGenerateQBRPage() {
  const [searchParams] = useSearchParams();
  const client = searchParams.get('client') || '';

  const currentYear = useMemo(() => new Date().getFullYear(), []);
  const currentQuarter = useMemo(() => getCurrentQuarter(), []);
  const currentMonth = useMemo(() => getCurrentMonth(), []);

  const [deckType, setDeckType] = useState('QBR');
  const [selectedYear, setSelectedYear] = useState(currentYear);
  const [selectedQuarter, setSelectedQuarter] = useState(`Q${currentQuarter}`);
  const [selectedMonth, setSelectedMonth] = useState(currentMonth);
  const defaultWbrRange = useMemo(() => getWbrDefaultRange(), []);
  const [wbrStartDate, setWbrStartDate] = useState(defaultWbrRange.startDate);
  const [wbrEndDate, setWbrEndDate] = useState(defaultWbrRange.endDate);
  const todayIso = useMemo(() => new Date().toISOString().slice(0, 10), []);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const cancelPollRef = useRef(false);

  // Patch upload state
  const [patchFile, setPatchFile] = useState(null);
  const [patchLoading, setPatchLoading] = useState(false);
  const [patchData, setPatchData] = useState(null);
  const [patchError, setPatchError] = useState('');
  const patchInputRef = useRef(null);

  // Backup upload state
  const [backupFile, setBackupFile] = useState(null);
  const [backupLoading, setBackupLoading] = useState(false);
  const [backupData, setBackupData] = useState(null);
  const [backupError, setBackupError] = useState('');
  const backupInputRef = useRef(null);

  const yearOptions = useMemo(
    () => Array.from({ length: 5 }, (_, index) => currentYear - index),
    [currentYear]
  );
  const availableQuarterOptions = useMemo(() => {
    if (selectedYear < currentYear) {
      return QUARTER_OPTIONS;
    }
    return QUARTER_OPTIONS.slice(0, currentQuarter);
  }, [selectedYear, currentYear, currentQuarter]);
  const availableMonthOptions = useMemo(() => {
    if (selectedYear < currentYear) {
      return MONTH_OPTIONS;
    }
    return MONTH_OPTIONS.filter((option) => option.value <= currentMonth);
  }, [selectedYear, currentYear, currentMonth]);
  const selectedRange = useMemo(() => {
    if (deckType === 'WBR') return { startDate: wbrStartDate, endDate: wbrEndDate };
    if (deckType === 'MBR') return getMonthDateRange(selectedYear, selectedMonth);
    return getQuarterDateRange(selectedYear, selectedQuarter);
  }, [deckType, selectedYear, selectedQuarter, selectedMonth, wbrStartDate, wbrEndDate]);
  const selectedPeriodLabel = useMemo(
    () => formatGeneratorPeriodLabel(deckType, selectedYear, selectedQuarter, selectedMonth, wbrStartDate, wbrEndDate),
    [deckType, selectedYear, selectedQuarter, selectedMonth, wbrStartDate, wbrEndDate]
  );

  useEffect(() => {
    if (!availableQuarterOptions.includes(selectedQuarter)) {
      setSelectedQuarter(availableQuarterOptions[availableQuarterOptions.length - 1]);
    }
  }, [availableQuarterOptions, selectedQuarter]);

  useEffect(() => {
    if (!availableMonthOptions.some((option) => option.value === selectedMonth)) {
      setSelectedMonth(availableMonthOptions[availableMonthOptions.length - 1]?.value || currentMonth);
    }
  }, [availableMonthOptions, selectedMonth, currentMonth]);

  // Reset everything when period selection changes
  useEffect(() => {
    setError('');
    setResult(null);
    setPatchFile(null);
    setPatchData(null);
    setPatchError('');
    setBackupFile(null);
    setBackupData(null);
    setBackupError('');
    if (patchInputRef.current) patchInputRef.current.value = '';
    if (backupInputRef.current) backupInputRef.current.value = '';
  }, [deckType, selectedYear, selectedQuarter, selectedMonth]);

  useEffect(() => () => { cancelPollRef.current = true; }, []);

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

  const handleSubmit = useCallback(async () => {
    if (!client) return;

    cancelPollRef.current = false;
    setSubmitting(true);
    setError('');
    setResult(null);

    try {
      const payload = { client_name: client, deck_type: deckType };
      if (deckType === 'QBR') {
        payload.year = selectedYear;
        payload.quarter = selectedQuarter;
      } else if (deckType === 'MBR') {
        payload.year = selectedYear;
        payload.month = selectedMonth;
      } else {
        payload.custom_start_date = wbrStartDate;
        payload.custom_end_date = wbrEndDate;
      }
      if (patchData) payload.patch_data_override = patchData;
      if (backupData) payload.backup_insights_override = backupData;

      const response = await qbrClient.post('/sharepoint/generate-qbr-assets', payload);
      const initData = response?.data;
      const genId = initData?.generationId;
      if (!genId) {
        setError(`Unable to start ${deckType} deck generation. Please try again.`);
        return;
      }
      for (let attempt = 0; attempt < 120; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 10000));
        if (cancelPollRef.current) return;
        const pollResp = await qbrClient.get(`/gamma/generations/${genId}`);
        const status = String(pollResp?.data?.status || '').toLowerCase();
        if (status === 'completed' || status === 'done') {
          setResult({ ...initData, generationComplete: true });
          return;
        }
        if (status === 'failed' || status === 'error') {
          setError(pollResp?.data?.last_error || `${deckType} deck generation failed. Please try again.`);
          return;
        }
        if (status === 'timeout') {
          setError(`${deckType} deck generation timed out. Please try again.`);
          return;
        }
      }
      setError('Generation is taking longer than expected. Please try again or check SharePoint directly.');
    } catch (apiError) {
      setError(extractErrorMessage(apiError, `Unable to generate the ${deckType} deck.`));
    } finally {
      setSubmitting(false);
    }
  }, [client, deckType, selectedYear, selectedQuarter, selectedMonth, wbrStartDate, wbrEndDate, patchData, backupData]);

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

  const uploadsBusy = patchLoading || backupLoading;

  return (
    <div className="p-8 pb-20 max-w-4xl mx-auto">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-text-muted">IMS Workflow</p>
          <h1 className="text-3xl md:text-4xl font-semibold tracking-tight text-text-primary">Generate Deck</h1>
          <p className="mt-1 text-sm text-text-secondary">
            The generator uses the same QBR and MBR period rules as the IMS dashboard.
          </p>
        </div>
        <Link to={`/agents/agent-digital-qbr/ims/dashboard?client=${encodeURIComponent(client)}`} className="btn btn-glass px-4 py-2">
          Back to Client Dashboard
        </Link>
      </header>

      <section className="glass-panel p-6">
        {/* Client name */}
        <div className="flex flex-col gap-2">
          <label htmlFor="ims-client" className="text-xs uppercase tracking-wide text-text-muted">
            Client Name
          </label>
          <input id="ims-client" type="text" value={client} readOnly />
        </div>

        {/* Deck type */}
        <div className="mt-5">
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

        {/* Year / Quarter / Month / Custom dates */}
        {deckType === 'WBR' ? (
          <div className="mt-5 grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="flex flex-col gap-2">
              <label htmlFor="ims-wbr-start" className="text-xs uppercase tracking-wide text-text-muted">
                Start Date
              </label>
              <input
                id="ims-wbr-start"
                type="date"
                value={wbrStartDate}
                max={wbrEndDate || todayIso}
                onChange={(event) => setWbrStartDate(event.target.value)}
              />
            </div>
            <div className="flex flex-col gap-2">
              <label htmlFor="ims-wbr-end" className="text-xs uppercase tracking-wide text-text-muted">
                End Date
              </label>
              <input
                id="ims-wbr-end"
                type="date"
                value={wbrEndDate}
                min={wbrStartDate}
                max={todayIso}
                onChange={(event) => setWbrEndDate(event.target.value)}
              />
            </div>
          </div>
        ) : (
          <div className="mt-5 grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="flex flex-col gap-2">
              <label htmlFor="ims-year" className="text-xs uppercase tracking-wide text-text-muted">
                Year
              </label>
              <select
                id="ims-year"
                value={selectedYear}
                onChange={(event) => setSelectedYear(Number(event.target.value))}
              >
                {yearOptions.map((year) => (
                  <option key={year} value={year}>
                    {year}
                  </option>
                ))}
              </select>
            </div>

            {deckType === 'QBR' ? (
              <div className="flex flex-col gap-2">
                <label htmlFor="ims-quarter" className="text-xs uppercase tracking-wide text-text-muted">
                  Quarter
                </label>
                <select
                  id="ims-quarter"
                  value={selectedQuarter}
                  onChange={(event) => setSelectedQuarter(event.target.value)}
                >
                  {availableQuarterOptions.map((quarter) => (
                    <option key={quarter} value={quarter}>
                      {quarter}
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="flex flex-col gap-2">
                <label htmlFor="ims-month" className="text-xs uppercase tracking-wide text-text-muted">
                  Month
                </label>
                <select
                  id="ims-month"
                  value={selectedMonth}
                  onChange={(event) => setSelectedMonth(Number(event.target.value))}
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

        <p className="mt-4 text-sm text-text-secondary">
          {deckType}: {selectedPeriodLabel}
          {deckType !== 'WBR' && (
            <>
              <br />
              Period: {selectedRange.startDate} to {selectedRange.endDate}
            </>
          )}
        </p>

        {/* ── Report Uploads ──────────────────────────────────── */}
        <div className="mt-7 border-t border-white/10 pt-6">
          <p className="text-xs uppercase tracking-wide text-text-muted mb-1">Optional Report Uploads</p>
          <p className="text-xs text-text-muted mb-5">
            Upload reports directly to extract data before generating the deck. If omitted, the system will try to fetch them from SharePoint.
          </p>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Patch Compliance */}
            <div>
              <p className="text-sm font-medium text-text-primary mb-1">Patch Compliance Report</p>
              <p className="text-xs text-text-muted mb-3">PDF format</p>

              <div className="flex items-center gap-2">
                <label
                  className={`btn btn-glass px-3 py-2 cursor-pointer flex items-center gap-2 text-sm ${patchLoading ? 'opacity-60 pointer-events-none' : ''}`}
                >
                  {patchLoading ? (
                    <><Loader2 size={13} className="animate-spin" /> Extracting…</>
                  ) : patchData ? (
                    <><CheckCircle2 size={13} className="text-teal-400" /> {patchFile?.name}</>
                  ) : (
                    <><Upload size={13} /> Choose PDF</>
                  )}
                  <input
                    ref={patchInputRef}
                    type="file"
                    accept=".pdf"
                    className="hidden"
                    onChange={handlePatchFileChange}
                    disabled={patchLoading}
                  />
                </label>

                {(patchFile || patchData) && !patchLoading && (
                  <button
                    type="button"
                    onClick={handleClearPatch}
                    className="btn btn-glass p-2"
                    title="Remove"
                  >
                    <X size={13} />
                  </button>
                )}
              </div>

              {patchError && <p className="mt-2 text-xs text-red-400">{patchError}</p>}
              {patchData && <PatchCompliancePreview data={patchData} />}
            </div>

            {/* Backup Report */}
            <div>
              <p className="text-sm font-medium text-text-primary mb-1">Backup Report</p>
              <p className="text-xs text-text-muted mb-3">Excel format (.xlsx)</p>

              <div className="flex items-center gap-2">
                <label
                  className={`btn btn-glass px-3 py-2 cursor-pointer flex items-center gap-2 text-sm ${backupLoading ? 'opacity-60 pointer-events-none' : ''}`}
                >
                  {backupLoading ? (
                    <><Loader2 size={13} className="animate-spin" /> Extracting…</>
                  ) : backupData ? (
                    <><CheckCircle2 size={13} className="text-blue-400" /> {backupFile?.name}</>
                  ) : (
                    <><Upload size={13} /> Choose Excel</>
                  )}
                  <input
                    ref={backupInputRef}
                    type="file"
                    accept=".xlsx,.xls"
                    className="hidden"
                    onChange={handleBackupFileChange}
                    disabled={backupLoading}
                  />
                </label>

                {(backupFile || backupData) && !backupLoading && (
                  <button
                    type="button"
                    onClick={handleClearBackup}
                    className="btn btn-glass p-2"
                    title="Remove"
                  >
                    <X size={13} />
                  </button>
                )}
              </div>

              {backupError && <p className="mt-2 text-xs text-red-400">{backupError}</p>}
              {backupData && <BackupHealthPreview data={backupData} />}
            </div>
          </div>
        </div>

        {/* Generate button */}
        <div className="mt-7">
          <button
            type="button"
            className="btn btn-primary px-5 py-2"
            disabled={submitting || uploadsBusy}
            onClick={() => void handleSubmit()}
          >
            {submitting ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Generating…
              </>
            ) : uploadsBusy ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Extracting reports…
              </>
            ) : (
              `Generate ${deckType}`
            )}
          </button>
        </div>

        {error && <p className="mt-4 text-sm text-red-400">{error}</p>}

        {result?.generationComplete && (
          <section className="mt-6 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-5">
            <h2 className="text-lg font-semibold text-emerald-300">
              {result?.request?.deck_type || deckType} Deck Generated
            </h2>
            <p className="mt-2 text-sm text-text-secondary">
              Period: {result?.request?.review_period_label || selectedPeriodLabel}
            </p>
            <p className="mt-1 text-sm text-text-secondary">
              SharePoint Path: {result?.uploaded_deck?.path || 'Stored successfully'}
            </p>
          </section>
        )}
      </section>
    </div>
  );
}
