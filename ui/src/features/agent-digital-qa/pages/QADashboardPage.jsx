import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';
import QAHeader from './QAHeader';

const qaClient = createAgentClient('agent-digital-qa');

function GradeBar({ dist, total, gradeOrder, gradeColors }) {
  return (
    <div className="space-y-2">
      {gradeOrder
        .filter(g => (dist[g] ?? 0) > 0)
        .map(({ key, label, color }) => {
          const count = dist[key] ?? 0;
          const pct = total > 0 ? Math.round((count / total) * 100) : 0;
          return (
            <div key={key}>
              <div className="flex justify-between text-xs mb-0.5">
                <span className="text-text-secondary">{label}</span>
                <span className="text-text-primary font-semibold">{count}</span>
              </div>
              <div className="h-1.5 rounded-full bg-white/10">
                <div className={`h-1.5 rounded-full ${color}`} style={{ width: `${pct}%`, transition: 'width 0.6s ease' }} />
              </div>
            </div>
          );
        })}
    </div>
  );
}

const TICKET_GRADES = [
  { key: 'excellent',         label: 'Excellent',         color: 'bg-green-500' },
  { key: 'good',              label: 'Good',               color: 'bg-blue-500' },
  { key: 'needs_improvement', label: 'Needs Improvement',  color: 'bg-amber-500' },
  { key: 'poor',              label: 'Poor',               color: 'bg-red-500' },
];

const SC_GRADES = [
  { key: 'Excellent', label: 'Excellent', color: 'bg-green-500' },
  { key: 'Good',      label: 'Good',      color: 'bg-blue-500' },
  { key: 'Fair',      label: 'Fair',      color: 'bg-amber-500' },
  { key: 'Poor',      label: 'Poor',      color: 'bg-red-500' },
  { key: 'Critical',  label: 'Critical',  color: 'bg-red-700' },
];

export default function QADashboardPage() {
  const navigate = useNavigate();
  const [ticketStats, setTicketStats] = useState(null);
  const [scStats, setScStats] = useState(null);
  const [liveStats, setLiveStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      qaClient.get('/dashboard').then(r => r.data).catch(() => null),
      qaClient.get('/dashboard/service-call').then(r => r.data).catch(() => null),
      qaClient.get('/live-qa/dashboard').then(r => r.data).catch(() => null),
    ]).then(([t, s, l]) => {
      setTicketStats(t);
      setScStats(s);
      setLiveStats(l);
    }).finally(() => setLoading(false));
  }, []);

  const tTotal = ticketStats?.total_audits ?? 0;
  const scTotal = scStats?.collated?.total_calls ?? 0;

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <QAHeader activeMode="overview" />

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

          {/* ── Ticket QA Card ── */}
          <div
            className="glass-panel p-6 cursor-pointer hover:bg-white/5 transition-colors group"
            onClick={() => navigate('ticket-qa')}
          >
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-2.5">
                <span className="w-2.5 h-2.5 rounded-full bg-brand" />
                <h2 className="text-xl font-bold text-text-primary">Ticket QA</h2>
              </div>
              <span className="text-brand text-sm font-semibold group-hover:opacity-70 transition-opacity">Open →</span>
            </div>

            <div className="grid grid-cols-3 gap-3 mb-5">
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Total Audits</p>
                <p className="text-2xl font-black text-text-primary">{tTotal}</p>
              </div>
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Avg Score</p>
                <p className="text-2xl font-black text-text-primary">{ticketStats?.average_percentage ?? 0}%</p>
              </div>
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Actionables</p>
                <p className="text-2xl font-black text-purple-400">{ticketStats?.halo_alerts?.total ?? 0}</p>
              </div>
            </div>

            {tTotal > 0 ? (
              <GradeBar dist={ticketStats.score_distribution ?? {}} total={tTotal} gradeOrder={TICKET_GRADES} />
            ) : (
              <p className="text-text-secondary text-sm">No ticket audits yet.</p>
            )}
          </div>

          {/* ── Service Call QA Card ── */}
          <div
            className="glass-panel p-6 cursor-pointer hover:bg-white/5 transition-colors group"
            onClick={() => navigate('service-call-qa')}
          >
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-2.5">
                <span className="w-2.5 h-2.5 rounded-full bg-green-400" />
                <h2 className="text-xl font-bold text-text-primary">Service Call QA</h2>
              </div>
              <span className="text-green-400 text-sm font-semibold group-hover:opacity-70 transition-opacity">Open →</span>
            </div>

            <div className="grid grid-cols-3 gap-3 mb-5">
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Total Calls</p>
                <p className="text-2xl font-black text-text-primary">{scTotal}</p>
              </div>
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Avg Score</p>
                <p className="text-2xl font-black text-text-primary">{scStats?.collated?.average_percentage ?? 0}%</p>
              </div>
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Auto-Fails</p>
                <p className="text-2xl font-black text-red-400">{scStats?.collated?.auto_fail_count ?? 0}</p>
              </div>
            </div>

            {scTotal > 0 ? (
              <GradeBar dist={scStats.collated.grade_distribution ?? {}} total={scTotal} gradeOrder={SC_GRADES} />
            ) : (
              <p className="text-text-secondary text-sm">No service call audits yet.</p>
            )}
          </div>

          {/* ── Live QA Card ── */}
          <div
            className="glass-panel p-6 cursor-pointer hover:bg-white/5 transition-colors group lg:col-span-2 border border-red-500/10"
            onClick={() => navigate('live-qa')}
          >
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-2.5">
                <span className="w-2.5 h-2.5 rounded-full bg-red-400 animate-pulse" />
                <h2 className="text-xl font-bold text-text-primary">Live Tickets QA</h2>
                <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-red-500/20 text-red-400 border border-red-500/30">LIVE</span>
              </div>
              <span className="text-red-400 text-sm font-semibold group-hover:opacity-70 transition-opacity">Open →</span>
            </div>

            <div className="grid grid-cols-5 gap-3 mb-4">
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Live Tickets</p>
                <p className="text-2xl font-black text-text-primary">{liveStats?.total_tickets ?? 0}</p>
              </div>
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Critical</p>
                <p className="text-2xl font-black text-red-400">{liveStats?.critical_tickets ?? 0}</p>
              </div>
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">At Risk</p>
                <p className="text-2xl font-black text-amber-400">{liveStats?.at_risk_tickets ?? 0}</p>
              </div>
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Healthy</p>
                <p className="text-2xl font-black text-green-400">{liveStats?.healthy_tickets ?? 0}</p>
              </div>
              <div className="glass-panel p-3 text-center">
                <p className="text-xs text-text-secondary mb-1">Total Flags</p>
                <p className="text-2xl font-black text-purple-400">{liveStats?.total_flags ?? 0}</p>
              </div>
            </div>

            {(liveStats?.total_tickets ?? 0) > 0 ? (
              <div className="space-y-2">
                {[
                  { key: 'critical', label: 'Critical', color: 'bg-red-500', count: liveStats?.health_distribution?.critical ?? 0 },
                  { key: 'at_risk',  label: 'At Risk',  color: 'bg-amber-500', count: liveStats?.health_distribution?.at_risk ?? 0 },
                  { key: 'healthy',  label: 'Healthy',  color: 'bg-green-500', count: liveStats?.health_distribution?.healthy ?? 0 },
                ].filter(h => h.count > 0).map(({ key, label, color, count }) => {
                  const pct = liveStats.total_tickets > 0 ? Math.round((count / liveStats.total_tickets) * 100) : 0;
                  return (
                    <div key={key}>
                      <div className="flex justify-between text-xs mb-0.5">
                        <span className="text-text-secondary">{label}</span>
                        <span className="text-text-primary font-semibold">{count}</span>
                      </div>
                      <div className="h-1.5 rounded-full bg-white/10">
                        <div className={`h-1.5 rounded-full ${color}`} style={{ width: `${pct}%`, transition: 'width 0.6s ease' }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <p className="text-text-secondary text-sm">No live tickets analysed yet. Run analysis to get started.</p>
            )}
          </div>

        </div>
      )}
    </div>
  );
}
