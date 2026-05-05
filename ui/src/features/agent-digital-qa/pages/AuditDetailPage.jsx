import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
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
    <span className={`px-3 py-1 rounded-full text-sm font-semibold ${styles[grade] || 'bg-white/10 text-text-secondary'}`}>
      {grade}
    </span>
  );
}

function ScoreBar({ score, maxScore }) {
  const pct = maxScore > 0 ? Math.min(Math.round((score / maxScore) * 100), 100) : 0;
  const color = pct >= 90 ? 'bg-green-500' : pct >= 75 ? 'bg-blue-500' : pct >= 50 ? 'bg-amber-500' : 'bg-red-500';
  return (
    <div className="flex items-center gap-3">
      <div className="flex-1 h-2 rounded-full bg-white/10">
        <div className={`h-2 rounded-full ${color}`} style={{ width: `${pct}%`, transition: 'width 0.6s ease' }} />
      </div>
      <span className="text-text-primary font-bold text-sm w-16 text-right">{score}/{maxScore}</span>
    </div>
  );
}

function SentimentBadge({ sentiment }) {
  const map = {
    Positive: 'bg-green-500/20 text-green-400 border-green-500/30',
    Neutral:  'bg-white/10 text-text-secondary border-white/20',
    Negative: 'bg-red-500/20 text-red-400 border-red-500/30',
  };
  return (
    <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${map[sentiment] || map['Neutral']}`}>
      {sentiment}
    </span>
  );
}

function BulletList({ items, color }) {
  if (!items?.length) return null;
  return (
    <ul className="space-y-2">
      {items.map((item, i) => (
        <li key={i} className="text-sm text-text-secondary flex gap-2">
          <span className={`${color} mt-0.5 shrink-0`}>•</span>{item}
        </li>
      ))}
    </ul>
  );
}

export default function AuditDetailPage() {
  const { auditId } = useParams();
  const navigate = useNavigate();
  const [audit, setAudit] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    qaClient.get(`/audits/${auditId}`)
      .then(res => setAudit(res.data))
      .catch(err => console.error('Failed to load audit:', err))
      .finally(() => setLoading(false));
  }, [auditId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
      </div>
    );
  }

  if (!audit) {
    return (
      <div className="p-8 text-center">
        <p className="text-text-secondary">Audit not found.</p>
        <button onClick={() => navigate(-1)} className="mt-4 text-brand hover:opacity-80 transition-opacity">
          ← Go Back
        </button>
      </div>
    );
  }

  const sentiment = audit.sentiment_summary ?? {};

  return (
    <div className="p-8 pb-20 max-w-4xl mx-auto">

      {/* Back nav */}
      <div className="flex items-center gap-3 mb-2">
        <button
          onClick={() => navigate('/agents/agent-digital-qa/audits')}
          className="text-text-secondary hover:text-text-primary transition-colors text-sm"
        >
          ← All Audits
        </button>
      </div>

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 mb-6">
        <div>
          <h1 className="text-3xl font-black text-text-primary">{audit.ticket_title}</h1>
          <p className="text-text-secondary mt-1">
            Ticket ID: {audit.ticket_id}
            {(audit.technician || audit.agent_id) && (
              <> · {audit.technician || `Agent #${audit.agent_id}`}</>
            )}
            {audit.client_name && <> · {audit.client_name}</>}
          </p>
          <p className="text-text-secondary text-sm mt-0.5">Audited: {new Date(audit.audited_at).toLocaleString()}</p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <GradeTag grade={audit.grade} />
          <p className="text-4xl font-black text-text-primary">{audit.percentage}%</p>
          <p className="text-text-secondary text-sm">{audit.total_score} / {audit.max_score} pts</p>
          {sentiment.overall && <SentimentBadge sentiment={sentiment.overall} />}
        </div>
      </div>

      {/* Ticket Summary */}
      {audit.ticket_summary && (
        <div className="glass-panel p-5 mb-4 border-l-4 border-brand/60">
          <p className="text-xs font-semibold text-brand uppercase tracking-wider mb-3">Ticket Summary</p>
          <p className="text-text-primary text-sm leading-relaxed">{audit.ticket_summary}</p>
        </div>
      )}

      {/* Overall score bar */}
      <div className="glass-panel p-5 mb-6">
        <div className="flex justify-between items-center mb-3">
          <h2 className="font-bold text-text-primary">Overall Score</h2>
          <span className="text-text-secondary text-sm">{audit.total_score} / {audit.max_score}</span>
        </div>
        <ScoreBar score={audit.total_score} maxScore={audit.max_score} />
      </div>

      {/* Individual parameter scores */}
      <div className="glass-panel p-6 mb-6">
        <h2 className="text-lg font-bold text-text-primary mb-5">Parameter Breakdown</h2>
        <div className="space-y-5">
          {Object.entries(audit.scores ?? {}).map(([key, param]) => (
            <div key={key}>
              <div className="flex justify-between items-center mb-1">
                <span className="text-text-primary font-semibold text-sm">{param.parameter_name}</span>
                {param.na
                  ? <span className="text-xs px-2 py-0.5 rounded bg-white/10 text-text-secondary">N/A</span>
                  : <span className="text-text-secondary text-xs">{param.score}/{param.max_score} pts</span>
                }
              </div>
              {param.na
                ? <div className="h-2 rounded-full bg-white/10" />
                : <ScoreBar score={param.score ?? 0} maxScore={param.max_score} />
              }
              <p className="text-text-secondary text-xs mt-1.5">{param.notes}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Strengths / Areas of Improvement / Opportunities / Recommendations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
        <div className="space-y-4">
          {audit.strengths?.length > 0 && (
            <div className="glass-panel p-5">
              <h3 className="text-sm font-bold text-green-400 mb-3 flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
                Strengths
              </h3>
              <BulletList items={audit.strengths} color="text-green-500" />
            </div>
          )}
          {audit.areas_of_improvement?.length > 0 && (
            <div className="glass-panel p-5">
              <h3 className="text-sm font-bold text-amber-400 mb-3 flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>
                Areas of Improvement
              </h3>
              <BulletList items={audit.areas_of_improvement} color="text-amber-500" />
            </div>
          )}
        </div>
        <div className="space-y-4">
          {audit.opportunities?.length > 0 && (
            <div className="glass-panel p-5">
              <h3 className="text-sm font-bold text-blue-400 mb-3 flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/></svg>
                Opportunities
              </h3>
              <BulletList items={audit.opportunities} color="text-blue-500" />
            </div>
          )}
          {audit.recommendations?.length > 0 && (
            <div className="glass-panel p-5">
              <h3 className="text-sm font-bold text-purple-400 mb-3 flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
                AI Recommendations
              </h3>
              <BulletList items={audit.recommendations} color="text-purple-500" />
            </div>
          )}
        </div>
      </div>

      {/* Sentiment Analysis */}
      {(sentiment.overall || sentiment.notable_moments?.length > 0) && (
        <div className="glass-panel p-5 mb-6">
          <h3 className="text-sm font-bold text-text-primary mb-4">Sentiment Analysis</h3>
          <div className="flex flex-wrap gap-4 mb-4">
            {sentiment.overall && (
              <div>
                <p className="text-xs text-text-secondary mb-1">Overall</p>
                <SentimentBadge sentiment={sentiment.overall} />
              </div>
            )}
            {sentiment.client_sentiment && (
              <div>
                <p className="text-xs text-text-secondary mb-1">Client</p>
                <SentimentBadge sentiment={sentiment.client_sentiment} />
              </div>
            )}
            {sentiment.technician_sentiment && (
              <div>
                <p className="text-xs text-text-secondary mb-1">Technician</p>
                <SentimentBadge sentiment={sentiment.technician_sentiment} />
              </div>
            )}
          </div>
          {sentiment.notable_moments?.length > 0 && (
            <div className="space-y-2 pt-3 border-t border-white/10">
              <p className="text-xs text-text-secondary font-semibold uppercase tracking-wider mb-2">Notable Moments</p>
              {sentiment.notable_moments.map((m, i) => (
                <div key={i} className="flex items-start gap-3 p-3 rounded-lg bg-white/5">
                  {m.source && (
                    <span className="text-xs font-semibold text-brand shrink-0 mt-0.5 capitalize">{m.source}</span>
                  )}
                  <p className="text-sm text-text-secondary">{m.observation}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Action Items */}
      {audit.action_items?.length > 0 && (
        <div className="glass-panel p-5 mb-6">
          <h3 className="text-sm font-bold text-text-primary mb-3">Action Items</h3>
          <div className="space-y-2">
            {audit.action_items.map((item, i) => (
              <div key={i} className="flex items-start gap-3 p-3 rounded-lg bg-white/5">
                <span className="w-6 h-6 rounded-full bg-brand/20 text-brand text-xs font-bold flex items-center justify-center shrink-0 mt-0.5">{i + 1}</span>
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-text-primary">{item.action}</p>
                  <p className="text-xs text-text-secondary mt-0.5">
                    Owner: {item.owner}
                    {item.due_date_mentioned && <span className="ml-2">· Due: {item.due_date_mentioned}</span>}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Flagged for Project */}
      {audit.flagged_for_project && (() => {
        const reason = audit.flagged_project_reason || {};
        const hours = audit.time_spent_minutes ? (audit.time_spent_minutes / 60).toFixed(1) : null;
        return (
          <div className="glass-panel p-5 mb-6 border border-violet-500/30">
            <div className="flex items-center gap-2 mb-3">
              <div className="w-7 h-7 rounded-lg bg-violet-500/20 flex items-center justify-center">
                <svg className="w-3.5 h-3.5 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M3 3v1.5M3 21v-6m0 0l2.77-.693a9 9 0 016.208.682l.108.054a9 9 0 006.086.71l3.114-.732a48.524 48.524 0 01-.005-10.499l-3.11.732a9 9 0 01-6.085-.711l-.108-.054a9 9 0 00-6.208-.682L3 4.5M3 15V4.5" />
                </svg>
              </div>
              <div className="flex-1">
                <h3 className="text-sm font-bold text-violet-400">Flagged for Project Escalation</h3>
                {hours && (
                  <p className="text-xs text-text-secondary mt-0.5">
                    {audit.ticket_type || 'Service Request'} · {hours}h logged (threshold: 2h)
                  </p>
                )}
              </div>
              <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-violet-500/15 text-violet-300 border border-violet-500/25">
                Project Candidate
              </span>
            </div>

            {reason.summary && (
              <p className="text-text-secondary text-sm leading-relaxed mb-4 pl-9">{reason.summary}</p>
            )}

            {reason.complexity_indicators?.length > 0 && (
              <div className="pl-9 mb-4">
                <p className="text-xs font-semibold text-text-secondary uppercase tracking-wider mb-2">Complexity Indicators</p>
                <ul className="space-y-1.5">
                  {reason.complexity_indicators.map((item, i) => (
                    <li key={i} className="text-xs text-text-secondary flex gap-2">
                      <span className="text-violet-400 shrink-0 mt-0.5">•</span>{item}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {reason.recommended_action && (
              <div className="ml-9 flex items-start gap-2 p-3 rounded-lg bg-violet-500/10 border border-violet-500/20">
                <svg className="w-3.5 h-3.5 text-violet-400 mt-0.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M13 7l5 5m0 0l-5 5m5-5H6" />
                </svg>
                <div>
                  <p className="text-xs font-semibold text-violet-300 mb-0.5">Recommended Action</p>
                  <p className="text-xs text-violet-200/80">{reason.recommended_action}</p>
                </div>
              </div>
            )}
          </div>
        );
      })()}

      {/* Audit ID / metadata */}
      <div className="glass-panel p-4">
        <p className="text-text-secondary text-xs font-mono">Audit ID: {audit.audit_id}</p>
      </div>

      <div className="flex gap-3 mt-6">
        <button
          onClick={() => navigate(-1)}
          className="px-5 py-2.5 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors"
        >
          ← Back
        </button>
      </div>
    </div>
  );
}
