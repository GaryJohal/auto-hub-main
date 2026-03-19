import { createAgentClient } from '@/lib/apiClient';

export const qbrClient = createAgentClient('agent-digital-qbr');

export const PARTNERS = ['Milner', 'Acrisure'];
export const DEFAULT_START_DATE = '2026-01-01';
export const DEFAULT_END_DATE = '2026-03-31';

export function partnerToSlug(partnerName) {
  return String(partnerName || '')
    .trim()
    .toLowerCase()
    .replace(/\s+/g, '-');
}

export function partnerFromSlug(slug) {
  const normalized = String(slug || '').trim().toLowerCase();
  if (normalized === 'milner') return 'Milner';
  if (normalized === 'acrisure') return 'Acrisure';
  return null;
}

export function normalizeDateFilters({ startDate, endDate } = {}) {
  const safeStart = isIsoDate(startDate) ? startDate : DEFAULT_START_DATE;
  const safeEnd = isIsoDate(endDate) ? endDate : DEFAULT_END_DATE;
  return { startDate: safeStart, endDate: safeEnd };
}

export function isIsoDate(value) {
  return /^\d{4}-\d{2}-\d{2}$/.test(String(value || ''));
}

export function toNumber(value) {
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : 0;
  }
  if (value == null) {
    return 0;
  }
  const parsed = Number.parseFloat(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

export function extractErrorMessage(error, fallbackMessage) {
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

export function normalizeCsatRating(rating) {
  const normalized = String(rating ?? '').trim().toLowerCase();
  if (normalized === 'positive' || normalized === 'neutral' || normalized === 'negative') {
    return normalized;
  }
  return 'other';
}

export function toDateKey(isoDateTime) {
  return String(isoDateTime || '').slice(0, 10);
}

export async function fetchPartnerData(partner, { startDate, endDate, forceRefresh = false }) {
  try {
    const response = await qbrClient.get('/trend-scorecard', {
      params: {
        partner,
        start_date: startDate,
        end_date: endDate,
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
}

export async function fetchCsatReviews({ startDate, endDate, forceRefresh = false, fetchAll = true, page = 1 }) {
  try {
    const response = await qbrClient.get('/csat', {
      params: {
        fetch_all: fetchAll,
        page,
        from_submitted_date: startDate,
        to_submitted_date: endDate,
        force_refresh: forceRefresh,
      },
    });

    const payload = response?.data?.data ?? {};
    const reviews = payload.results ?? [];
    return {
      reviews,
      total: payload.total ?? reviews.length,
      totalPages: payload.total_pages ?? 1,
      currentPage: payload.current ?? 1,
    };
  } catch (error) {
    return {
      reviews: [],
      total: 0,
      totalPages: 1,
      currentPage: 1,
      error: extractErrorMessage(error, 'Failed to fetch CSAT data'),
    };
  }
}

export function getKpiValueByName(record, kpiNames) {
  const lookup = new Set(kpiNames.map((name) => name.toLowerCase()));
  const manualKpis = Array.isArray(record?.manual_kpis) ? record.manual_kpis : [];
  const found = manualKpis.find((kpi) => lookup.has(String(kpi?.name ?? '').toLowerCase()));
  return found ? toNumber(found.value) : 0;
}

export function buildAgentReport(records, partnerName) {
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
        agentName: identifier || `Unknown (${email})`,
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

  return Array.from(grouped.values()).sort((a, b) => a.agentName.localeCompare(b.agentName));
}

export function rowTotal(record) {
  const manualKpis = Array.isArray(record?.manual_kpis) ? record.manual_kpis : [];
  return manualKpis.reduce((sum, kpi) => sum + toNumber(kpi?.value), 0);
}

export function totalManualValue(records) {
  return records.reduce((sum, record) => sum + rowTotal(record), 0);
}

export function dailyManualTotals(records) {
  const totals = new Map();

  for (const record of records) {
    const date = record?.date;
    if (!date) continue;
    totals.set(date, (totals.get(date) ?? 0) + rowTotal(record));
  }

  return Array.from(totals.entries())
    .map(([label, value]) => ({ label, value, date: label }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

export function sumManualKpis(records) {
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

export function emailManualTotals(records) {
  const totals = new Map();
  for (const record of records) {
    const email = record?.email || 'unknown@example.com';
    totals.set(email, (totals.get(email) ?? 0) + rowTotal(record));
  }

  return Array.from(totals.entries())
    .map(([label, value]) => ({ label, value }))
    .sort((a, b) => b.value - a.value);
}

export function formatDateRange(records) {
  const dates = records.map((row) => row?.date).filter(Boolean).sort();
  if (!dates.length) return '-';
  if (dates[0] === dates[dates.length - 1]) return dates[0];
  return `${dates[0]} to ${dates[dates.length - 1]}`;
}

export function buildCsatSummary(reviews) {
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

export function csatRatingDistribution(reviews) {
  const summary = buildCsatSummary(reviews);
  return [
    { label: 'Positive', value: summary.positiveCount },
    { label: 'Neutral', value: summary.neutralCount },
    { label: 'Negative', value: summary.negativeCount },
  ];
}

export function csatDailyReviewTotals(reviews) {
  const totals = new Map();
  for (const review of reviews) {
    const day = toDateKey(review?.submitted_date);
    if (!day) continue;
    totals.set(day, (totals.get(day) ?? 0) + 1);
  }

  return Array.from(totals.entries())
    .map(([label, value]) => ({ label, value, date: label }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

export function buildCsatCompanyReport(reviews) {
  const grouped = new Map();

  for (const review of reviews) {
    const company = review?.company?.trim() || 'Unknown Company';
    if (!grouped.has(company)) {
      grouped.set(company, {
        company,
        totalReviews: 0,
        positiveCount: 0,
        neutralCount: 0,
        negativeCount: 0,
        csatScore: 0,
      });
    }

    const row = grouped.get(company);
    row.totalReviews += 1;
    const rating = normalizeCsatRating(review?.rating);
    if (rating === 'positive') row.positiveCount += 1;
    if (rating === 'neutral') row.neutralCount += 1;
    if (rating === 'negative') row.negativeCount += 1;
  }

  return Array.from(grouped.values())
    .map((row) => ({
      ...row,
      csatScore: row.totalReviews > 0 ? (row.positiveCount / row.totalReviews) * 100 : 0,
    }))
    .sort((a, b) => b.totalReviews - a.totalReviews);
}

export function buildCsatTeamMemberReport(reviews) {
  const grouped = new Map();

  for (const review of reviews) {
    const company = review?.company?.trim() || 'Unknown Company';
    const members = Array.isArray(review?.team_members) && review.team_members.length
      ? review.team_members
      : [{ identifier: null, full_name: 'Unassigned', email: null, manager: null }];

    for (const member of members) {
      const memberName = member?.full_name?.trim() || member?.identifier?.trim() || 'Unknown Team Member';
      const memberEmail = member?.email?.trim() || '-';
      const managerName = member?.manager?.name?.trim() || 'Unknown Manager';
      const managerEmail = member?.manager?.email?.trim() || '-';
      const key = (member?.email || member?.identifier || `${memberName}:${managerName}`).toLowerCase();

      if (!grouped.has(key)) {
        grouped.set(key, {
          memberName,
          memberEmail,
          managerName,
          managerEmail,
          companies: new Set(),
          totalReviews: 0,
          positiveCount: 0,
          neutralCount: 0,
          negativeCount: 0,
        });
      }

      const row = grouped.get(key);
      row.companies.add(company);
      row.totalReviews += 1;
      const rating = normalizeCsatRating(review?.rating);
      if (rating === 'positive') row.positiveCount += 1;
      if (rating === 'neutral') row.neutralCount += 1;
      if (rating === 'negative') row.negativeCount += 1;
    }
  }

  return Array.from(grouped.values())
    .map((row) => ({
      memberName: row.memberName,
      memberEmail: row.memberEmail,
      managerName: row.managerName,
      managerEmail: row.managerEmail,
      companies: Array.from(row.companies).sort((a, b) => a.localeCompare(b)),
      totalReviews: row.totalReviews,
      positiveCount: row.positiveCount,
      neutralCount: row.neutralCount,
      negativeCount: row.negativeCount,
      csatScore: row.totalReviews > 0 ? (row.positiveCount / row.totalReviews) * 100 : 0,
    }))
    .sort((a, b) => b.totalReviews - a.totalReviews);
}

