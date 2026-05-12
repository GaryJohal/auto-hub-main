import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';
import QAHeader from './QAHeader';

const qaClient = createAgentClient('agent-digital-qa');
const LIMIT = 10;

function GradeTag({ grade }) {
  const styles = {
    'Excellent':         'bg-green-500/20 text-green-400 border border-green-500/30',
    'Good':              'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    'Needs Improvement': 'bg-amber-500/20 text-amber-400 border border-amber-500/30',
    'Poor':              'bg-red-500/20 text-red-400 border border-red-500/30',
  };
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-semibold ${styles[grade] || 'bg-white/10 text-text-secondary'}`}>
      {grade}
    </span>
  );
}

function ScoreBar({ score }) {
  const color =
    score >= 90 ? 'bg-green-500' :
    score >= 70 ? 'bg-blue-500'  :
    score >= 50 ? 'bg-amber-500' :
    'bg-red-500';
  return (
    <div className="flex items-center gap-3">
      <div className="flex-1 h-2 rounded-full bg-white/10">
        <div className={`h-2 rounded-full ${color}`} style={{ width: `${score}%`, transition: 'width 0.6s ease' }} />
      </div>
      <span className="text-sm font-bold text-text-primary w-12 text-right">{score}%</span>
    </div>
  );
}

function TechnicianCard({ tech, onSelectAudit }) {
  const [expanded,    setExpanded]    = useState(false);
  const [audits,      setAudits]      = useState([]);
  const [total,       setTotal]       = useState(0);
  const [page,        setPage]        = useState(1);
  const [loading,     setLoading]     = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  const avatarBg = tech.colour   || '#3b82f6';
  const initials = tech.initials || tech.label.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();

  const fetchAudits = (pageNum, replace = false) => {
    const setter = pageNum === 1 ? setLoading : setLoadingMore;
    setter(true);

    const params = { page: pageNum, limit: LIMIT };
    if (tech.agent_id != null) {
      params.agent_id = tech.agent_id;
    } else {
      params.technician = tech.label;
    }

    qaClient.get('/dashboard/audits', { params })
      .then(res => {
        const { data, total: t } = res.data;
        setAudits(prev => replace ? data : [...prev, ...data]);
        setTotal(t);
        setPage(pageNum);
      })
      .catch(err => console.error('Failed to load technician audits:', err))
      .finally(() => setter(false));
  };

  const handleExpand = () => {
    const next = !expanded;
    setExpanded(next);
    if (next && audits.length === 0) fetchAudits(1, true);
  };

  return (
    <div className="glass-panel overflow-hidden">
      <button
        onClick={handleExpand}
        className="w-full flex items-center gap-4 p-5 text-left hover:bg-white/5 transition-colors"
      >
        <div
          className="w-10 h-10 rounded-full flex items-center justify-center text-white font-bold text-sm shrink-0"
          style={{ backgroundColor: avatarBg }}
        >
          {initials}
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-text-primary font-semibold truncate">{tech.label}</p>
          <p className="text-text-secondary text-xs mt-0.5">
            {tech.jobtitle ? `${tech.jobtitle} · ` : ''}
            {tech.total_audits} audit{tech.total_audits !== 1 ? 's' : ''}
          </p>
        </div>
        <div className="flex items-center gap-4 shrink-0">
          <div className="w-36 hidden sm:block">
            <ScoreBar score={tech.average_score} />
          </div>
          <span className="text-xs text-text-secondary">{expanded ? '▲' : '▼'}</span>
        </div>
      </button>

      {expanded && (
        <div className="border-t border-white/10">
          {loading ? (
            <div className="flex justify-center py-8">
              <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-brand" />
            </div>
          ) : audits.length === 0 ? (
            <p className="text-text-secondary text-sm p-5">No audits.</p>
          ) : (
            <>
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-text-secondary border-b border-white/10">
                    <th className="text-left px-5 py-2.5 font-medium">Ticket</th>
                    <th className="text-left px-5 py-2.5 font-medium hidden sm:table-cell">Client</th>
                    <th className="text-left px-5 py-2.5 font-medium hidden md:table-cell">Team</th>
                    <th className="text-left px-5 py-2.5 font-medium">Score</th>
                    <th className="text-left px-5 py-2.5 font-medium">Grade</th>
                    <th className="text-left px-5 py-2.5 font-medium hidden md:table-cell">Date</th>
                    <th className="px-5 py-2.5"></th>
                  </tr>
                </thead>
                <tbody>
                  {audits.map(audit => (
                    <tr
                      key={audit.audit_id}
                      className="border-b border-white/5 hover:bg-white/5 transition-colors cursor-pointer"
                      onClick={() => onSelectAudit(audit.audit_id)}
                    >
                      <td className="px-5 py-3">
                        <div className="text-text-primary font-medium max-w-xs truncate">{audit.ticket_title}</div>
                        <div className="text-xs text-text-secondary">#{audit.ticket_id}</div>
                      </td>
                      <td className="px-5 py-3 text-text-secondary hidden sm:table-cell">{audit.client_name || '—'}</td>
                      <td className="px-5 py-3 text-text-secondary text-xs hidden md:table-cell">{audit.team || '—'}</td>
                      <td className="px-5 py-3 text-text-primary font-bold">{audit.percentage}%</td>
                      <td className="px-5 py-3"><GradeTag grade={audit.grade} /></td>
                      <td className="px-5 py-3 text-text-secondary hidden md:table-cell">
                        {new Date(audit.audited_at).toLocaleDateString()}
                      </td>
                      <td className="px-5 py-3 text-brand text-xs">View →</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {audits.length < total && (
                <div className="px-5 py-3 border-t border-white/5">
                  <button
                    onClick={() => fetchAudits(page + 1)}
                    disabled={loadingMore}
                    className="text-xs text-brand hover:opacity-80 transition-opacity disabled:opacity-50"
                  >
                    {loadingMore ? 'Loading…' : `Load more (${total - audits.length} remaining)`}
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function TechniciansPage() {
  const navigate = useNavigate();
  const [data,    setData]    = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    qaClient.get('/dashboard/technicians')
      .then(res => setData(res.data))
      .catch(err => console.error('Failed to load technicians:', err))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 pb-20 max-w-6xl mx-auto">
      <QAHeader activeMode="ticket-qa" />

      <div className="flex items-center gap-2 text-sm text-text-secondary mb-3">
        <button
          onClick={() => navigate('/agents/agent-digital-qa/ticket-qa')}
          className="hover:text-text-primary transition-colors"
        >
          Ticket QA
        </button>
        <span>/</span>
        <span className="text-text-primary">Technicians</span>
      </div>

      <div className="mb-8">
        <h1 className="text-3xl font-black text-text-primary">Technicians</h1>
        {data && (
          <p className="text-text-secondary mt-1">
            {data.total_technicians} technicians · {data.total_audits} audits · {data.average_percentage}% overall avg
          </p>
        )}
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : (
        <div className="space-y-3">
          {(data?.technicians ?? []).map(tech => (
            <TechnicianCard
              key={tech.label}
              tech={tech}
              onSelectAudit={auditId => navigate(`/agents/agent-digital-qa/audits/${auditId}`)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
