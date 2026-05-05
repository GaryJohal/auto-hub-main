import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

function GradeTag({ grade }) {
  const styles = {
    'Excellent': 'bg-green-500/20 text-green-400 border border-green-500/30',
    'Good':      'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    'Fair':      'bg-amber-500/20 text-amber-400 border border-amber-500/30',
    'Poor':      'bg-orange-500/20 text-orange-400 border border-orange-500/30',
    'Critical':  'bg-red-500/20 text-red-400 border border-red-500/30',
  };
  return (
    <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${styles[grade] || 'bg-white/10 text-text-secondary'}`}>
      {grade}
    </span>
  );
}

function formatMinutes(mins) {
  if (!mins && mins !== 0) return '—';
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  if (h === 0) return `${m}m`;
  return m > 0 ? `${h}h ${m}m` : `${h}h`;
}

export default function FlaggedProjectsPage() {
  const navigate = useNavigate();
  const [audits, setAudits] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    qaClient.get('/flagged-projects')
      .then(res => setAudits(res.data))
      .catch(err => console.error('Failed to load flagged projects:', err))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 pb-20 max-w-6xl mx-auto">

      {/* Header */}
      <div className="flex items-center gap-3 mb-2">
        <button
          onClick={() => navigate('/agents/agent-digital-qa/ticket-qa')}
          className="text-text-secondary hover:text-text-primary transition-colors text-sm"
        >
          ← Back to Ticket QA
        </button>
      </div>

      <div className="flex items-center gap-3 mb-6">
        <div className="w-8 h-8 rounded-lg bg-violet-500/20 flex items-center justify-center">
          <svg className="w-4 h-4 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M3 3v1.5M3 21v-6m0 0l2.77-.693a9 9 0 016.208.682l.108.054a9 9 0 006.086.71l3.114-.732a48.524 48.524 0 01-.005-10.499l-3.11.732a9 9 0 01-6.085-.711l-.108-.054a9 9 0 00-6.208-.682L3 4.5M3 15V4.5" />
          </svg>
        </div>
        <div>
          <h1 className="text-3xl font-black text-text-primary">Flagged for Project</h1>
          <p className="text-text-secondary text-sm mt-0.5">
            Service Request tickets where engineers logged more than 2 hours — candidates for project escalation.
          </p>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-48">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : audits.length === 0 ? (
        <div className="glass-panel p-12 text-center">
          <div className="w-12 h-12 rounded-full bg-violet-500/10 flex items-center justify-center mx-auto mb-4">
            <svg className="w-6 h-6 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M3 3v1.5M3 21v-6m0 0l2.77-.693a9 9 0 016.208.682l.108.054a9 9 0 006.086.71l3.114-.732a48.524 48.524 0 01-.005-10.499l-3.11.732a9 9 0 01-6.085-.711l-.108-.054a9 9 0 00-6.208-.682L3 4.5M3 15V4.5" />
            </svg>
          </div>
          <p className="text-text-primary font-semibold mb-1">No tickets flagged for project</p>
          <p className="text-text-secondary text-sm">Service Request tickets exceeding 2 hours will appear here automatically.</p>
        </div>
      ) : (
        <>
          <p className="text-text-secondary text-sm mb-4">{audits.length} ticket{audits.length !== 1 ? 's' : ''} flagged</p>
          <div className="space-y-4">
            {audits.map(audit => {
              const reason = audit.flagged_project_reason || {};
              return (
                <div key={audit.audit_id} className="glass-panel p-5 border border-violet-500/20">
                  <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap mb-1">
                        <span className="text-xs px-2 py-0.5 rounded bg-violet-500/15 text-violet-300 font-semibold border border-violet-500/25">
                          {audit.ticket_type || 'Service Request'}
                        </span>
                        <GradeTag grade={audit.grade} />
                        <span className="text-xs text-text-secondary">#{audit.ticket_id}</span>
                      </div>
                      <h3
                        className="text-text-primary font-bold text-base cursor-pointer hover:text-brand transition-colors"
                        onClick={() => navigate(`/agents/agent-digital-qa/audits/${audit.audit_id}`)}
                      >
                        {audit.ticket_title || 'Untitled Ticket'}
                      </h3>
                      <p className="text-text-secondary text-xs mt-0.5">
                        {audit.technician || `Agent #${audit.agent_id}`}
                        {audit.client_name && <> · {audit.client_name}</>}
                        {audit.team && <> · {audit.team}</>}
                        <> · {new Date(audit.audited_at).toLocaleDateString()}</>
                      </p>
                    </div>
                    <div className="flex flex-col items-end gap-1 shrink-0">
                      <div className="flex items-center gap-1.5">
                        <svg className="w-3.5 h-3.5 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                        <span className="text-violet-400 font-bold text-sm">{formatMinutes(audit.time_spent_minutes)}</span>
                      </div>
                      <span className="text-text-secondary text-xs">{audit.percentage}% QA score</span>
                    </div>
                  </div>

                  {/* AI project flag reason */}
                  {reason.summary && (
                    <div className="mt-4 pt-4 border-t border-white/10">
                      <p className="text-xs font-semibold text-violet-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                        <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
                        </svg>
                        AI Escalation Analysis
                      </p>
                      <p className="text-text-secondary text-sm leading-relaxed mb-3">{reason.summary}</p>

                      {reason.complexity_indicators?.length > 0 && (
                        <div className="mb-3">
                          <p className="text-xs text-text-secondary font-semibold mb-1.5">Complexity Indicators</p>
                          <ul className="space-y-1">
                            {reason.complexity_indicators.map((item, i) => (
                              <li key={i} className="text-xs text-text-secondary flex gap-2">
                                <span className="text-violet-400 shrink-0">•</span>{item}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {reason.recommended_action && (
                        <div className="flex items-start gap-2 p-3 rounded-lg bg-violet-500/10 border border-violet-500/20">
                          <svg className="w-3.5 h-3.5 text-violet-400 mt-0.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                            <path strokeLinecap="round" strokeLinejoin="round" d="M13 7l5 5m0 0l-5 5m5-5H6" />
                          </svg>
                          <p className="text-xs text-violet-300">{reason.recommended_action}</p>
                        </div>
                      )}
                    </div>
                  )}

                  <div className="mt-3 flex justify-end">
                    <button
                      onClick={() => navigate(`/agents/agent-digital-qa/audits/${audit.audit_id}`)}
                      className="text-xs text-brand hover:opacity-80 transition-opacity"
                    >
                      View full audit →
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
