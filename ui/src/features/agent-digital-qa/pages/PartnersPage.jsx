import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';
import QAHeader from './QAHeader';

const qaClient = createAgentClient('agent-digital-qa');

const GRADE_COLS = [
  { label: 'Excellent',   key: 'excellent',         color: 'text-green-400' },
  { label: 'Good',        key: 'good',               color: 'text-blue-400' },
  { label: 'Needs Impr.', key: 'needs_improvement',  color: 'text-amber-400' },
  { label: 'Poor',        key: 'poor',               color: 'text-red-400' },
];

function GradeBar({ dist, total }) {
  const segments = [
    { key: 'excellent',        color: 'bg-green-500' },
    { key: 'good',             color: 'bg-blue-500' },
    { key: 'needs_improvement',color: 'bg-amber-500' },
    { key: 'poor',             color: 'bg-red-500' },
  ];
  return (
    <div className="flex h-1.5 rounded-full overflow-hidden gap-px mt-3">
      {segments.map(({ key, color }) => {
        const pct = total > 0 ? ((dist[key] ?? 0) / total) * 100 : 0;
        return pct > 0 ? (
          <div key={key} className={`h-full ${color}`} style={{ width: `${pct}%` }} />
        ) : null;
      })}
    </div>
  );
}

export default function PartnersPage() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    qaClient.get('/dashboard/partners')
      .then(res => setData(res.data))
      .catch(err => console.error('Failed to load partners:', err))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 pb-20 max-w-5xl mx-auto">
      <QAHeader activeMode="ticket-qa" />

      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-sm text-text-secondary mb-3">
        <button
          onClick={() => navigate('/agents/agent-digital-qa/ticket-qa')}
          className="hover:text-text-primary transition-colors"
        >
          Ticket QA
        </button>
        <span>/</span>
        <span className="text-text-primary">Partners</span>
      </div>

      {/* Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-black text-text-primary">Partners</h1>
        {data && (
          <p className="text-text-secondary mt-1">
            {data.total_partners} partners · {data.total_audits} audits · {data.average_percentage}% overall avg
          </p>
        )}
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : (
        <div className="space-y-3">
          {(data?.partners ?? []).map(p => (
            <div
              key={p.client_name}
              className="glass-panel p-5 cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => navigate(`/agents/agent-digital-qa/partners/${encodeURIComponent(p.client_name)}`)}
            >
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-text-primary font-semibold">{p.client_name}</p>
                  <p className="text-text-secondary text-xs mt-0.5">
                    {p.total_audits} audit{p.total_audits !== 1 ? 's' : ''}
                  </p>
                </div>
                <div className="flex items-center gap-6">
                  <div className="hidden sm:flex gap-4 text-xs">
                    {GRADE_COLS.map(({ label, key, color }) => (
                      <span key={key}>
                        <span className={`font-bold ${color}`}>{p.score_distribution[key] ?? 0}</span>
                        <span className="text-text-secondary ml-1">{label}</span>
                      </span>
                    ))}
                  </div>
                  <span className="text-xl font-black text-cyan-400 w-16 text-right">{p.average_percentage}%</span>
                  <span className="text-text-secondary text-xs">→</span>
                </div>
              </div>
              <GradeBar dist={p.score_distribution} total={p.total_audits} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
