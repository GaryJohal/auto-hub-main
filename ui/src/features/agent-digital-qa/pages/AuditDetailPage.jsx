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
  const pct = maxScore > 0 ? Math.round((score / maxScore) * 100) : 0;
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
        <button onClick={() => navigate('/agents/agent-digital-qa')} className="mt-4 text-brand hover:opacity-80 transition-opacity">
          ← Back to Dashboard
        </button>
      </div>
    );
  }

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
        </div>
      </div>

      {/* AI Summary */}
      {audit.summary && (Array.isArray(audit.summary) ? audit.summary.length > 0 : audit.summary) && (
        <div className="glass-panel p-5 mb-4 border-l-4 border-brand/60">
          <p className="text-xs font-semibold text-brand uppercase tracking-wider mb-3">AI Audit Summary</p>
          {Array.isArray(audit.summary) ? (
            <ul className="space-y-1.5">
              {audit.summary.map((point, i) => (
                <li key={i} className="flex items-start gap-2 text-sm text-text-primary leading-relaxed">
                  <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-brand/70 shrink-0" />
                  {point}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-text-primary text-sm leading-relaxed">{audit.summary}</p>
          )}
        </div>
      )}

      {/* AI Recommendations */}
      {Array.isArray(audit.recommendations) && audit.recommendations.length > 0 && (
        <div className="glass-panel p-5 mb-6 border-l-4 border-amber-500/60">
          <p className="text-xs font-semibold text-amber-400 uppercase tracking-wider mb-3">AI Recommendations</p>
          <ul className="space-y-1.5">
            {audit.recommendations.map((rec, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-text-primary leading-relaxed">
                <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-amber-400/70 shrink-0" />
                {rec}
              </li>
            ))}
          </ul>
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
          {Object.entries(audit.scores).map(([key, param]) => (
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

      {/* Audit ID / metadata */}
      <div className="glass-panel p-4">
        <p className="text-text-secondary text-xs font-mono">Audit ID: {audit.audit_id}</p>
      </div>

      <div className="flex gap-3 mt-6">
        <button
          onClick={() => navigate('/agents/agent-digital-qa')}
          className="px-5 py-2.5 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors"
        >
          Dashboard
        </button>
      </div>
    </div>
  );
}
