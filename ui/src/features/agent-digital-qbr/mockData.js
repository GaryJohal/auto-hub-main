/**
 * @typedef {Object} QBRDashboardViewModel
 * @property {{ title: string, environments: string[], defaultEnvironment: string }} header
 * @property {{ startDate: string, endDate: string }} dateWindow
 * @property {{ title: string, subtitle: string, cards: Array<{ key: string, label: string, value: string }> }} summaryCards
 * @property {Array<{ date: string, value: number }>} trendSeries
 * @property {Array<{ key: string, label: string, percent: number }>} mixBreakdown
 * @property {Array<{ partner: string, value: number }>} partnerRows
 * @property {Array<{ id: string, partnerName: string, agentsCount: number, totalBillableHours: number }>} clientCards
 */

/** @type {QBRDashboardViewModel} */
export const qbrDashboardMock = {
  header: {
    title: 'Business Intelligence Board',
    environments: ['MDE', 'IMS'],
    defaultEnvironment: 'MDE',
  },
  dateWindow: {
    startDate: '2026-01-01',
    endDate: '2026-03-31',
  },
  summaryCards: {
    title: 'Customer Satisfaction (CSAT)',
    subtitle: 'Click to open company, team-member, and manager level CSAT insights.',
    cards: [
      { key: 'csat', label: 'CSAT Score', value: '81.3%' },
      { key: 'reviews', label: 'Total Reviews', value: '32' },
      { key: 'positive', label: 'Positive', value: '26' },
      { key: 'neutralNegative', label: 'Neutral / Negative', value: '3 / 3' },
    ],
  },
  trendSeries: [
    { date: '2026-01-01', value: 18 },
    { date: '2026-01-08', value: 33 },
    { date: '2026-01-15', value: 28 },
    { date: '2026-01-22', value: 41 },
    { date: '2026-01-29', value: 36 },
    { date: '2026-02-05', value: 45 },
    { date: '2026-02-12', value: 39 },
    { date: '2026-02-19', value: 31 },
    { date: '2026-02-26', value: 42 },
    { date: '2026-03-05', value: 37 },
    { date: '2026-03-09', value: 34 },
  ],
  mixBreakdown: [
    { key: 'billable_hours', label: 'Billable Hours', percent: 13.8 },
    { key: 'billed_hours', label: 'Billed Hours', percent: 12.4 },
    { key: 'non_billable_hours', label: 'Non-Billable Hours', percent: 3.3 },
    { key: 'tickets_closed', label: 'Tickets Closed', percent: 33.3 },
    { key: 'tickets_worked', label: 'Tickets Worked', percent: 37.2 },
  ],
  partnerRows: [
    { partner: 'Milner', value: 278 },
    { partner: 'Acrisure', value: 249 },
    { partner: 'Northstar', value: 203 },
  ],
  clientCards: [
    { id: 'milner', partnerName: 'Milner', agentsCount: 1, totalBillableHours: 278.0 },
    { id: 'acrisure', partnerName: 'Acrisure', agentsCount: 1, totalBillableHours: 249.0 },
  ],
};

