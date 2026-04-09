import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';
import { partnerToSlug } from '../lib/teamGpsData';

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

function getFileNameFromHeaders(headers, fallback) {
  const customName = headers?.['x-deck-file-name'];
  if (customName) return customName;

  const contentDisposition = headers?.['content-disposition'] || '';
  const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i);
  if (utf8Match?.[1]) {
    return decodeURIComponent(utf8Match[1]);
  }

  const plainMatch = contentDisposition.match(/filename="?([^"]+)"?/i);
  if (plainMatch?.[1]) {
    return plainMatch[1];
  }

  return fallback;
}

export default function QBRMDEGenerateQBRPage() {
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
  const [downloadUrl, setDownloadUrl] = useState('');
  const [downloadFileName, setDownloadFileName] = useState('');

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
  const backLink = useMemo(
    () => `/agents/agent-digital-qbr/partners/${partnerToSlug(client)}`,
    [client]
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
    if (downloadUrl) {
      URL.revokeObjectURL(downloadUrl);
    }
    setDownloadUrl('');
    setDownloadFileName('');
  }, [deckType, selectedYear, selectedQuarter, selectedMonth]);

  useEffect(() => () => {
    if (downloadUrl) {
      URL.revokeObjectURL(downloadUrl);
    }
  }, [downloadUrl]);

  const handleSubmit = useCallback(async () => {
    if (!client) return;

    setSubmitting(true);
    setError('');
    if (downloadUrl) {
      URL.revokeObjectURL(downloadUrl);
    }
    setDownloadUrl('');
    setDownloadFileName('');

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

      const response = await qbrClient.post('/mde/generate-deck', payload, {
        responseType: 'blob',
      });

      const blob = new Blob([response.data], {
        type:
          response.headers?.['content-type'] ||
          'application/vnd.openxmlformats-officedocument.presentationml.presentation',
      });
      const nextDownloadUrl = URL.createObjectURL(blob);
      const fallbackFileName = `${partnerToSlug(client)}-${deckType.toLowerCase()}-${selectedYear}.pptx`;

      setDownloadUrl(nextDownloadUrl);
      setDownloadFileName(getFileNameFromHeaders(response.headers, fallbackFileName));
    } catch (apiError) {
      setError(extractErrorMessage(apiError, `Unable to generate the ${deckType} deck.`));
    } finally {
      setSubmitting(false);
    }
  }, [client, deckType, selectedYear, selectedQuarter, selectedMonth, downloadUrl]);

  if (!client) {
    return (
      <div className="p-8 pb-20 max-w-7xl mx-auto">
        <div className="glass-panel p-8 text-center">
          <h1 className="text-2xl font-semibold text-text-primary">Client Not Selected</h1>
          <p className="text-text-secondary mt-2">Please select a client from the MDE tab first.</p>
          <Link to="/agents/agent-digital-qbr" className="btn btn-glass mt-6">
            Back to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="p-8 pb-20 max-w-4xl mx-auto">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-text-muted">MDE Workflow</p>
          <h1 className="text-3xl md:text-4xl font-semibold tracking-tight text-text-primary">Generate Deck</h1>
          <p className="mt-1 text-sm text-text-secondary">
            Select the deck type and reporting period for the MDE Phase 1 presentation.
          </p>
        </div>
        <Link to={backLink} className="btn btn-glass px-4 py-2">
          Back to Client Dashboard
        </Link>
      </header>

      <section className="glass-panel p-6">
        <div className="flex flex-col gap-2">
          <label htmlFor="mde-client" className="text-xs uppercase tracking-wide text-text-muted">
            Client Name
          </label>
          <input id="mde-client" type="text" value={client} readOnly />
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
            <label htmlFor="mde-year" className="text-xs uppercase tracking-wide text-text-muted">
              Year
            </label>
            <select
              id="mde-year"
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
              <label htmlFor="mde-quarter" className="text-xs uppercase tracking-wide text-text-muted">
                Quarter
              </label>
              <select
                id="mde-quarter"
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
              <label htmlFor="mde-month" className="text-xs uppercase tracking-wide text-text-muted">
                Month
              </label>
              <select
                id="mde-month"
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

        {downloadUrl && (
          <section className="mt-6 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-5">
            <h2 className="text-lg font-semibold text-emerald-300">Deck Generated</h2>
            <p className="mt-2 text-sm text-text-secondary">
              Period: {selectedPeriodLabel}
            </p>
            <div className="mt-4">
              <a href={downloadUrl} download={downloadFileName} className="btn btn-primary px-5 py-2">
                Download Deck
              </a>
            </div>
          </section>
        )}
      </section>
    </div>
  );
}
