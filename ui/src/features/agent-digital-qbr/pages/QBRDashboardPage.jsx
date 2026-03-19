import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import { Loader2 } from 'lucide-react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';
import { qbrDashboardMock } from '../mockData';
import { IMS_CLIENT_OPTIONS } from '../lib/imsClients';

const PIE_COLORS = [
  'var(--color-brand-main)',
  '#10b981',
  '#f59e0b',
  '#3b82f6',
  '#8b5cf6',
];

const qbrClient = createAgentClient('agent-digital-qbr');
const SUPPORTED_PARTNERS = ['Milner', 'Acrisure'];

function toNumber(value) {
  if (typeof value === 'number') return Number.isFinite(value) ? value : 0;
  if (value === null || value === undefined) return 0;
  const parsed = Number.parseFloat(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function normalizeCsatRating(rating) {
  const normalized = String(rating ?? '').trim().toLowerCase();
  if (normalized === 'positive' || normalized === 'neutral' || normalized === 'negative') {
    return normalized;
  }
  return 'other';
}

function toSlug(value) {
  return String(value).trim().toLowerCase().replace(/[^a-z0-9]+/g, '_');
}

function isIsoDate(value) {
  return /^\d{4}-\d{2}-\d{2}$/.test(String(value || ''));
}

function getKpiValueByName(record, kpiNames) {
  const lookup = new Set(kpiNames.map((name) => name.toLowerCase()));
  const manualKpis = Array.isArray(record?.manual_kpis) ? record.manual_kpis : [];
  const found = manualKpis.find((kpi) => lookup.has(String(kpi?.name ?? '').toLowerCase()));
  return found ? toNumber(found.value) : 0;
}

function buildAgentReport(records, partnerName) {
  const grouped = new Map();

  for (const record of records) {
    const identifier = record?.identifier?.trim() || null;
    const email = record?.email || 'unknown@example.com';
    const keyIdentifier = identifier ?? `unknown:${email.toLowerCase()}`;
    const groupKey = `${partnerName}::${keyIdentifier}`;

    if (!grouped.has(groupKey)) {
      grouped.set(groupKey, {
        partner: partnerName,
        identifier,
        email,
        billableHours: 0,
        nonBillableHours: 0,
        ticketsClosed: 0,
        ticketsWorked: 0,
      });
    }

    const row = grouped.get(groupKey);
    row.billableHours += getKpiValueByName(record, ['Billable Hours', 'Billed Hours']);
    row.nonBillableHours += getKpiValueByName(record, ['Non-Billable Hours', 'Non Billable Hours']);
    row.ticketsClosed += getKpiValueByName(record, ['Tickets Closed']);
    row.ticketsWorked += getKpiValueByName(record, ['Tickets Worked']);
  }

  return Array.from(grouped.values());
}

function dailyManualTotals(records) {
  const totals = new Map();

  for (const record of records) {
    const date = record?.date;
    if (!date) continue;

    const manualKpis = Array.isArray(record?.manual_kpis) ? record.manual_kpis : [];
    const rowTotal = manualKpis.reduce((sum, kpi) => sum + toNumber(kpi?.value), 0);
    totals.set(date, (totals.get(date) ?? 0) + rowTotal);
  }

  return Array.from(totals.entries())
    .map(([date, value]) => ({ date, value }))
    .sort((a, b) => a.date.localeCompare(b.date));
}

function sumManualKpis(records) {
  const totals = new Map();

  for (const record of records) {
    const manualKpis = Array.isArray(record?.manual_kpis) ? record.manual_kpis : [];
    for (const kpi of manualKpis) {
      const label = String(kpi?.name ?? '').trim();
      if (!label) continue;
      totals.set(label, (totals.get(label) ?? 0) + toNumber(kpi?.value));
    }
  }

  return Array.from(totals.entries())
    .map(([label, value]) => ({ label, value }))
    .sort((a, b) => b.value - a.value);
}

function buildCsatSummary(reviews) {
  let positiveCount = 0;
  let neutralCount = 0;
  let negativeCount = 0;

  for (const review of reviews) {
    const rating = normalizeCsatRating(review?.rating);
    if (rating === 'positive') positiveCount += 1;
    if (rating === 'neutral') neutralCount += 1;
    if (rating === 'negative') negativeCount += 1;
  }

  const totalReviews = reviews.length;
  const csatScore = totalReviews > 0 ? (positiveCount / totalReviews) * 100 : 0;

  return { totalReviews, positiveCount, neutralCount, negativeCount, csatScore };
}

function extractErrorMessage(error, fallbackMessage) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (detail && typeof detail === 'object') {
    try {
      return JSON.stringify(detail);
    } catch {
      return fallbackMessage;
    }
  }
  return error?.message || fallbackMessage;
}

export default function QBRDashboardPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [data, setData] = useState(qbrDashboardMock);
  const [fetching, setFetching] = useState(false);
  const [fetchError, setFetchError] = useState('');
  const [csatError, setCsatError] = useState('');
  const [partnerErrors, setPartnerErrors] = useState({});

  const [selectedEnvironment, setSelectedEnvironment] = useState(data.header.defaultEnvironment);
  const [dateWindow, setDateWindow] = useState(() => ({
    startDate: isIsoDate(searchParams.get('start_date')) ? searchParams.get('start_date') : data.dateWindow.startDate,
    endDate: isIsoDate(searchParams.get('end_date')) ? searchParams.get('end_date') : data.dateWindow.endDate,
  }));

  const trendMax = useMemo(
    () => Math.max(0, ...data.trendSeries.map((point) => point.value)),
    [data.trendSeries]
  );

  const partnerMax = useMemo(
    () => Math.max(1, ...data.partnerRows.map((partner) => partner.value)),
    [data.partnerRows]
  );

  const kpiPieData = useMemo(
    () =>
      data.mixBreakdown.map((item) => ({
        name: item.label,
        value: item.percent,
      })),
    [data.mixBreakdown]
  );

  const fetchDashboardData = useCallback(async ({ forceRefresh = false, environment = selectedEnvironment } = {}) => {
    if (environment !== 'MDE') {
      return;
    }

    setFetching(true);
    setFetchError('');
    setCsatError('');
    setPartnerErrors({});

    const fetchTrendForPartner = async (partner) => {
      try {
        const response = await qbrClient.get('/trend-scorecard', {
          params: {
            partner,
            start_date: dateWindow.startDate,
            end_date: dateWindow.endDate,
            force_refresh: forceRefresh,
          },
        });
        return { partner, records: response?.data?.data?.data ?? [] };
      } catch (error) {
        return {
          partner,
          records: [],
          error: extractErrorMessage(error, `Failed to fetch trend data for ${partner}`),
        };
      }
    };

    const fetchCsat = async () => {
      try {
        const response = await qbrClient.get('/csat', {
          params: {
            fetch_all: true,
            from_submitted_date: dateWindow.startDate,
            to_submitted_date: dateWindow.endDate,
            force_refresh: forceRefresh,
          },
        });
        return { reviews: response?.data?.data?.results ?? [] };
      } catch (error) {
        return {
          reviews: [],
          error: extractErrorMessage(error, 'Failed to fetch CSAT data'),
        };
      }
    };

    try {
      const [partnerPayloads, csatPayload] = await Promise.all([
        Promise.all(SUPPORTED_PARTNERS.map((partner) => fetchTrendForPartner(partner))),
        fetchCsat(),
      ]);

      const nextPartnerErrors = partnerPayloads.reduce((acc, payload) => {
        if (payload.error) acc[payload.partner] = payload.error;
        return acc;
      }, {});

      const csatSummary = buildCsatSummary(csatPayload.reviews);
      const allRecords = partnerPayloads.flatMap((payload) => payload.records);
      const trendSeries = dailyManualTotals(allRecords);
      const kpiTotals = sumManualKpis(allRecords).slice(0, 5);
      const kpiTotalValue = kpiTotals.reduce((sum, row) => sum + row.value, 0);

      const partnerSummaries = partnerPayloads.map((payload) => {
        const reportRows = buildAgentReport(payload.records, payload.partner);
        const totalBillableHours = reportRows.reduce((sum, row) => sum + row.billableHours, 0);

        return {
          partnerName: payload.partner,
          agentCount: reportRows.length,
          totalBillableHours,
        };
      });

      const nextData = {
        ...qbrDashboardMock,
        dateWindow: { ...dateWindow },
        summaryCards: {
          ...qbrDashboardMock.summaryCards,
          cards: [
            { key: 'csat', label: 'CSAT Score', value: `${csatSummary.csatScore.toFixed(1)}%` },
            { key: 'reviews', label: 'Total Reviews', value: String(csatSummary.totalReviews) },
            { key: 'positive', label: 'Positive', value: String(csatSummary.positiveCount) },
            {
              key: 'neutralNegative',
              label: 'Neutral / Negative',
              value: `${csatSummary.neutralCount} / ${csatSummary.negativeCount}`,
            },
          ],
        },
        trendSeries: trendSeries.length > 0 ? trendSeries : qbrDashboardMock.trendSeries,
        mixBreakdown:
          kpiTotals.length > 0
            ? kpiTotals.map((row) => ({
                key: toSlug(row.label),
                label: row.label,
                percent: Number((kpiTotalValue > 0 ? (row.value / kpiTotalValue) * 100 : 0).toFixed(1)),
              }))
            : qbrDashboardMock.mixBreakdown,
        partnerRows:
          partnerSummaries.length > 0
            ? partnerSummaries.map((row) => ({
                partner: row.partnerName,
                value: Number(row.totalBillableHours.toFixed(1)),
              }))
            : qbrDashboardMock.partnerRows,
        clientCards:
          partnerSummaries.length > 0
            ? partnerSummaries.map((row) => ({
                id: toSlug(row.partnerName),
                partnerName: row.partnerName,
                agentsCount: row.agentCount,
                totalBillableHours: Number(row.totalBillableHours.toFixed(1)),
              }))
            : qbrDashboardMock.clientCards,
      };

      setData(nextData);
      setPartnerErrors(nextPartnerErrors);
      setCsatError(csatPayload.error || '');

      if (partnerPayloads.every((payload) => payload.error) && csatPayload.error) {
        setFetchError('Unable to fetch Digital QBR data. Showing existing dashboard values.');
      }
    } catch (error) {
      setFetchError(extractErrorMessage(error, 'Unable to fetch Digital QBR dashboard data'));
    } finally {
      setFetching(false);
    }
  }, [dateWindow, selectedEnvironment]);

  useEffect(() => {
    void fetchDashboardData({ forceRefresh: false, environment: 'MDE' });
  }, []); // initial load only

  const handleEnvironmentSelect = (environment) => {
    setSelectedEnvironment(environment);
    if (environment === 'MDE') {
      void fetchDashboardData({ forceRefresh: false, environment });
    }
  };

  const handleDateChange = (key, value) => {
    setDateWindow((prev) => ({ ...prev, [key]: value }));
  };

  const handleFetchReport = () => {
    void fetchDashboardData({ forceRefresh: true, environment: selectedEnvironment });
  };

  const handleOpenCstatDetails = () => {
    navigate(`/agents/agent-digital-qbr/csat?start_date=${dateWindow.startDate}&end_date=${dateWindow.endDate}`);
  };

  const handleOpenClientInsights = (partnerName) => {
    const partnerSlug = String(partnerName || '').trim().toLowerCase().replace(/\s+/g, '-');
    navigate(`/agents/agent-digital-qbr/partners/${partnerSlug}?start_date=${dateWindow.startDate}&end_date=${dateWindow.endDate}`);
  };

  const handleOpenImsClientDashboard = (clientName) => {
    const encodedClient = encodeURIComponent(String(clientName || '').trim());
    navigate(`/agents/agent-digital-qbr/ims/dashboard?client=${encodedClient}`);
  };

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <div className="flex flex-col items-center text-center gap-4 mb-8">
        <h1 className="text-4xl font-black tracking-tight text-text-primary">{data.header.title}</h1>

        <div className="glass-panel p-1 inline-flex gap-1">
          {data.header.environments.map((environment) => {
            const isActive = selectedEnvironment === environment;

            return (
              <button
                key={environment}
                type="button"
                onClick={() => handleEnvironmentSelect(environment)}
                className={`px-5 py-2 rounded-md text-sm font-semibold transition-colors ${
                  isActive
                    ? 'bg-brand text-primary-foreground'
                    : 'text-text-secondary hover:text-text-primary hover:bg-white/5'
                }`}
              >
                {environment}
              </button>
            );
          })}
        </div>
      </div>

      {selectedEnvironment === 'MDE' && (
      <div className="glass-panel p-5 max-w-3xl mx-auto mb-8">
        <p className="text-xs uppercase tracking-wider font-semibold text-text-muted mb-4">Select Date Window</p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="flex flex-col gap-1">
            <label htmlFor="qbr-start-date" className="text-xs font-medium text-text-secondary uppercase">
              Start Date
            </label>
            <input
              id="qbr-start-date"
              type="date"
              value={dateWindow.startDate}
              onChange={(event) => handleDateChange('startDate', event.target.value)}
            />
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="qbr-end-date" className="text-xs font-medium text-text-secondary uppercase">
              End Date
            </label>
            <input
              id="qbr-end-date"
              type="date"
              value={dateWindow.endDate}
              onChange={(event) => handleDateChange('endDate', event.target.value)}
            />
          </div>
        </div>

        <div className="mt-4">
          <button
            type="button"
            className="btn btn-primary px-5 py-2 text-xs uppercase tracking-wide disabled:opacity-60"
            onClick={handleFetchReport}
            disabled={fetching}
          >
            {fetching ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Fetching...
              </>
            ) : (
              'Fetch Report'
            )}
          </button>
        </div>
        {fetching && (
          <div className="mt-3 inline-flex items-center gap-2 text-xs text-text-secondary">
            <Loader2 size={12} className="animate-spin text-brand" />
            Syncing data from TeamGPS...
          </div>
        )}
      </div>
      )}

      {fetchError && (
        <div className="glass-panel border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300 mb-6">
          {fetchError}
        </div>
      )}

      {selectedEnvironment === 'IMS' ? (
        <section className="max-w-5xl mx-auto">
          <header className="mb-6 text-center">
            <h2 className="text-3xl md:text-4xl font-bold tracking-tight text-text-primary">IMS Workspace</h2>
            <p className="mt-2 text-text-secondary">Select a client to open its IMS dashboard.</p>
          </header>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {IMS_CLIENT_OPTIONS.map((clientName) => (
              <div
                key={clientName}
                className="glass-panel p-5 cursor-pointer hover:border-brand/40 transition-colors flex items-center justify-center min-h-[100px]"
                onClick={() => handleOpenImsClientDashboard(clientName)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    handleOpenImsClientDashboard(clientName);
                  }
                }}
                role="button"
                tabIndex={0}
              >
                <h3 className="text-xl font-semibold text-text-primary text-center">
                  {clientName}
                </h3>
              </div>
            ))}
          </div>
        </section>
      ) : (
      <>
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 mb-6">
        <div
          className="glass-panel p-5 cursor-pointer hover:border-brand/40 transition-colors"
          onClick={handleOpenCstatDetails}
          onKeyDown={(event) => {
            if (event.key === 'Enter' || event.key === ' ') {
              event.preventDefault();
              handleOpenCstatDetails();
            }
          }}
          role="button"
          tabIndex={0}
        >
          <h2 className="text-3xl font-semibold text-text-primary mb-1">{data.summaryCards.title}</h2>
          <p className="text-sm text-text-secondary">{data.summaryCards.subtitle}</p>
          {csatError && (
            <p className="text-sm text-amber-400 mt-3">
              CSAT data unavailable: {csatError}
            </p>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-4">
            {data.summaryCards.cards.map((card) => (
              <div key={card.key} className="rounded-xl border border-glass-border bg-background-secondary p-4">
                <p className="text-xs uppercase tracking-wide text-text-muted">{card.label}</p>
                <p className="text-3xl font-bold text-text-primary mt-1">{card.value}</p>
              </div>
            ))}
          </div>

          <button
            type="button"
            onClick={handleOpenCstatDetails}
            className="text-sm text-brand hover:text-text-primary mt-4 transition-colors"
          >
            Open CSAT details
          </button>
        </div>

        <div className="glass-panel p-5">
          <h3 className="text-3xl font-semibold text-text-primary mb-1">Daily Trend</h3>
          <p className="text-sm text-text-secondary">Total manual KPI value by date across partners</p>

          <div className="h-64 mt-5">
            {data.trendSeries.length === 0 ? (
              <div className="h-full flex items-center justify-center text-sm text-text-muted">
                No trend data available for this range.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.trendSeries}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--color-glass-border-val)" />
                  <XAxis dataKey="date" tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                  <YAxis tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--color-bg-secondary)',
                      border: '1px solid var(--color-glass-border-val)',
                      color: 'var(--color-text-main)',
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="value"
                    stroke="var(--color-brand-main)"
                    strokeWidth={2.5}
                    dot={{ fill: 'var(--color-brand-main)', r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>

          <div className="flex justify-between mt-2 text-xs text-text-muted">
            <span>{data.trendSeries[0]?.date}</span>
            <span>Max: {trendMax}</span>
            <span>{data.trendSeries[data.trendSeries.length - 1]?.date}</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 mb-8">
        <div className="glass-panel p-5">
          <h3 className="text-3xl font-semibold text-text-primary mb-1">KPI Mix</h3>
          <p className="text-sm text-text-secondary">Share of manual KPI totals</p>

          <div className="mt-4 flex flex-col lg:flex-row gap-5">
            <div className="h-56 w-full lg:w-64 shrink-0">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={kpiPieData} dataKey="value" innerRadius={60} outerRadius={95} stroke="none">
                    {kpiPieData.map((item, index) => (
                      <Cell key={item.name} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                </PieChart>
              </ResponsiveContainer>
            </div>

            <div className="flex-1 flex flex-col gap-2">
              {data.mixBreakdown.map((item, index) => (
                <div key={item.key} className="rounded-xl border border-glass-border bg-background-secondary p-3 flex items-center justify-between">
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: PIE_COLORS[index % PIE_COLORS.length] }}
                    />
                    <span className="text-base text-text-secondary truncate">{item.label}</span>
                  </div>
                  <span className="text-base font-semibold text-text-primary">{item.percent}%</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="glass-panel p-5">
          <h3 className="text-3xl font-semibold text-text-primary mb-1">Partner Comparison</h3>
          <p className="text-sm text-text-secondary">Total billable hours contribution by partner</p>

          <div className="mt-5 space-y-4">
            {data.partnerRows.map((partner) => (
              <div key={partner.partner}>
                <div className="flex items-center justify-between text-sm mb-1">
                  <span className="text-text-secondary">{partner.partner}</span>
                  <span className="font-semibold text-text-primary">{partner.value}</span>
                </div>
                <div className="h-2.5 rounded-full bg-background-secondary border border-glass-border overflow-hidden">
                  <div
                    className="h-full rounded-full bg-brand transition-all"
                    style={{ width: `${(partner.value / partnerMax) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <h3 className="text-3xl font-bold text-text-primary mb-4">Individual Clients Data</h3>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {data.clientCards.map((client) => (
          <div
            key={client.id}
            className="glass-panel p-5 cursor-pointer hover:border-brand/40 transition-colors"
            onClick={() => handleOpenClientInsights(client.partnerName)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                handleOpenClientInsights(client.partnerName);
              }
            }}
            role="button"
            tabIndex={0}
          >
            <h4 className="text-4xl font-bold text-text-primary mb-4">{client.partnerName}</h4>

            <div className="space-y-3">
              <div className="rounded-xl border border-glass-border bg-background-secondary p-3">
                <p className="text-xs uppercase tracking-wide text-text-muted">Partner Name</p>
                <p className="text-base text-text-primary font-medium mt-1">{client.partnerName}</p>
              </div>

              <div className="rounded-xl border border-glass-border bg-background-secondary p-3">
                <p className="text-xs uppercase tracking-wide text-text-muted">Agents Count</p>
                <p className="text-base text-text-primary font-medium mt-1">{client.agentsCount}</p>
              </div>

              <div className="rounded-xl border border-glass-border bg-background-secondary p-3">
                <p className="text-xs uppercase tracking-wide text-text-muted">Total Billable Hours</p>
                <p className="text-base text-text-primary font-medium mt-1">{client.totalBillableHours}</p>
              </div>
            </div>

            <button
              type="button"
              className="text-sm text-brand hover:text-text-primary mt-4 transition-colors"
              onClick={() => handleOpenClientInsights(client.partnerName)}
            >
              Open detailed insights
            </button>
            {partnerErrors[client.partnerName] && (
              <p className="text-sm text-amber-400 mt-3">
                Data unavailable: {partnerErrors[client.partnerName]}
              </p>
            )}
          </div>
        ))}
      </div>
      </>
      )}
    </div>
  );
}
