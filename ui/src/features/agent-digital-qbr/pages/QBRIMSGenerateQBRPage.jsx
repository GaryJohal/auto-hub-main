import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';

const qbrClient = createAgentClient('agent-digital-qbr');
const DECK_TYPE_OPTIONS = ['QBR', 'MBR'];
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

function formatGeneratorPeriodLabel(deckType, year, quarter, month) {
  if (deckType === 'MBR') {
    return `${MONTH_OPTIONS.find((option) => option.value === month)?.shortLabel || 'Month'} ${year}`;
  }
  return `${quarter} ${year}`;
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
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const cancelPollRef = useRef(false);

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
    if (deckType === 'MBR') {
      return getMonthDateRange(selectedYear, selectedMonth);
    }
    return getQuarterDateRange(selectedYear, selectedQuarter);
  }, [deckType, selectedYear, selectedQuarter, selectedMonth]);
  const selectedPeriodLabel = useMemo(
    () => formatGeneratorPeriodLabel(deckType, selectedYear, selectedQuarter, selectedMonth),
    [deckType, selectedYear, selectedQuarter, selectedMonth]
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

  useEffect(() => {
    setError('');
    setResult(null);
  }, [deckType, selectedYear, selectedQuarter, selectedMonth]);

  useEffect(() => () => { cancelPollRef.current = true; }, []);

  const handleSubmit = useCallback(async () => {
    if (!client) return;

    cancelPollRef.current = false;
    setSubmitting(true);
    setError('');
    setResult(null);

    try {
      const payload = {
        client_name: client,
        deck_type: deckType,
        year: selectedYear,
      };
      if (deckType === 'MBR') {
        payload.month = selectedMonth;
      } else {
        payload.quarter = selectedQuarter;
      }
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
  }, [client, deckType, selectedYear, selectedQuarter, selectedMonth]);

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
        <div className="flex flex-col gap-2">
          <label htmlFor="ims-client" className="text-xs uppercase tracking-wide text-text-muted">
            Client Name
          </label>
          <input id="ims-client" type="text" value={client} readOnly />
        </div>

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
                  {option}
                </button>
              );
            })}
          </div>
        </div>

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

        <p className="mt-4 text-sm text-text-secondary">
          {deckType}: {selectedPeriodLabel}
          <br />
          Period: {selectedRange.startDate} to {selectedRange.endDate}
        </p>

        <div className="mt-6">
          <button type="button" className="btn btn-primary px-5 py-2" disabled={submitting} onClick={() => void handleSubmit()}>
            {submitting ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Generating...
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
