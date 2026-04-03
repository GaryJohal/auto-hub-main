import { useEffect, useState } from 'react';
import { createAgentClient } from '@/lib/apiClient';
import QAHeader from './QAHeader';

const qaClient = createAgentClient('agent-digital-qa');

// ── Shared micro-components ───────────────────────────────────────────────────

function ScoreRing({ percentage, grade }) {
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (percentage / 100) * circumference;
  const color =
    grade === 'Excellent' ? '#22c55e' :
    grade === 'Good'      ? '#3b82f6' :
    grade === 'Fair'      ? '#f59e0b' : '#ef4444';
  return (
    <div className="relative flex items-center justify-center" style={{ width: 128, height: 128 }}>
      <svg width="128" height="128" viewBox="0 0 128 128" className="-rotate-90">
        <circle cx="64" cy="64" r={radius} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="10" />
        <circle
          cx="64" cy="64" r={radius} fill="none"
          stroke={color} strokeWidth="10"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          strokeLinecap="round"
          style={{ transition: 'stroke-dashoffset 0.8s ease' }}
        />
      </svg>
      <div className="absolute flex flex-col items-center">
        <span className="text-2xl font-black text-text-primary">{percentage}%</span>
        <span className="text-xs text-text-secondary mt-0.5">{grade}</span>
      </div>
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

// ── Individual call detail ────────────────────────────────────────────────────

function CallDetail({ data, onBack }) {
  const totalAwarded = data.total_score_awarded ?? 0;
  const totalMax     = data.total_max_score ?? 100;
  const percentage   = data.percentage ?? 0;
  const grade        = data.grade ?? 'N/A';
  const auditedAt    = data.audited_at ? new Date(data.audited_at).toLocaleString() : '—';
  const callName     = data.call_name || data.video_id || 'Service Call';

  return (
    <div className="space-y-6">
      {/* Breadcrumb / back */}
      <div className="flex items-center gap-3">
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 text-sm text-text-secondary hover:text-text-primary transition-colors"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="15 18 9 12 15 6"/></svg>
          All Calls
        </button>
        <span className="text-white/20">/</span>
        <span className="text-sm text-text-primary font-medium truncate max-w-md">{callName}</span>
      </div>

      {/* Hero score card */}
      <div className="glass-panel p-6 flex flex-col sm:flex-row items-center gap-6">
        <ScoreRing percentage={percentage} grade={grade} />
        <div className="flex-1 min-w-0 text-center sm:text-left">
          <h2 className="text-lg font-bold text-text-primary mb-1 line-clamp-2">{callName}</h2>
          <p className="text-text-secondary text-sm mb-3 line-clamp-3">{data.call_summary}</p>
          <div className="flex flex-wrap gap-3 justify-center sm:justify-start">
            <div className="glass-panel px-4 py-2 text-center">
              <p className="text-xs text-text-secondary">Score</p>
              <p className="text-lg font-black text-text-primary">{totalAwarded} / {totalMax}</p>
            </div>
            <div className="glass-panel px-4 py-2 text-center">
              <p className="text-xs text-text-secondary">Grade</p>
              <p className="text-lg font-black text-text-primary">{grade}</p>
            </div>
            <div className="glass-panel px-4 py-2 text-center">
              <p className="text-xs text-text-secondary">Audited</p>
              <p className="text-sm font-semibold text-text-primary">{auditedAt}</p>
            </div>
            {data.sentiment_summary?.overall && (
              <div className="glass-panel px-4 py-2 flex flex-col items-center justify-center gap-1">
                <p className="text-xs text-text-secondary">Sentiment</p>
                <SentimentBadge sentiment={data.sentiment_summary.overall} />
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Parameter scores */}
      <div className="glass-panel p-6">
        <h2 className="text-lg font-bold text-text-primary mb-4">Parameter Scores</h2>
        <div className="space-y-3">
          {(data.scores ?? []).map((s) => {
            const pct = s.max_score > 0 ? Math.round((s.score_awarded / s.max_score) * 100) : 0;
            const barColor = pct >= 90 ? 'bg-green-500' : pct >= 70 ? 'bg-blue-500' : pct >= 50 ? 'bg-amber-500' : 'bg-red-500';
            return (
              <div key={s.s_no}>
                <div className="flex items-start justify-between gap-2 mb-1">
                  <div className="flex-1 min-w-0">
                    <span className="text-sm text-text-primary font-medium">{s.parameter_name}</span>
                    <span className="ml-2 text-xs text-text-secondary">{s.parameter_code}</span>
                    {s.auto_fail_triggered && (
                      <span className="ml-2 px-1.5 py-0.5 rounded text-xs font-semibold bg-red-500/20 text-red-400 border border-red-500/30">Auto-Fail</span>
                    )}
                  </div>
                  <span className="text-sm font-bold text-text-primary shrink-0">{s.score_awarded}/{s.max_score}</span>
                </div>
                <div className="h-1.5 rounded-full bg-white/10">
                  <div className={`h-1.5 rounded-full ${barColor}`} style={{ width: `${pct}%`, transition: 'width 0.6s ease' }} />
                </div>
                {s.notes && <p className="text-xs text-text-secondary mt-1 line-clamp-2">{s.notes}</p>}
              </div>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="space-y-4">
          {data.strengths?.length > 0 && (
            <div className="glass-panel p-5">
              <h3 className="text-sm font-bold text-green-400 mb-3 flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
                Strengths
              </h3>
              <ul className="space-y-2">
                {data.strengths.map((s, i) => (
                  <li key={i} className="text-sm text-text-secondary flex gap-2">
                    <span className="text-green-500 mt-0.5 shrink-0">•</span>{s}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {data.areas_of_improvement?.length > 0 && (
            <div className="glass-panel p-5">
              <h3 className="text-sm font-bold text-amber-400 mb-3 flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>
                Areas of Improvement
              </h3>
              <ul className="space-y-2">
                {data.areas_of_improvement.map((s, i) => (
                  <li key={i} className="text-sm text-text-secondary flex gap-2">
                    <span className="text-amber-500 mt-0.5 shrink-0">•</span>{s}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
        <div className="space-y-4">
          {data.opportunities?.length > 0 && (
            <div className="glass-panel p-5">
              <h3 className="text-sm font-bold text-blue-400 mb-3 flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/></svg>
                Opportunities
              </h3>
              <ul className="space-y-2">
                {data.opportunities.map((s, i) => (
                  <li key={i} className="text-sm text-text-secondary flex gap-2">
                    <span className="text-blue-500 mt-0.5 shrink-0">•</span>{s}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {data.recommendations?.length > 0 && (
            <div className="glass-panel p-5">
              <h3 className="text-sm font-bold text-purple-400 mb-3 flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
                Recommendations
              </h3>
              <ul className="space-y-2">
                {data.recommendations.map((s, i) => (
                  <li key={i} className="text-sm text-text-secondary flex gap-2">
                    <span className="text-purple-500 mt-0.5 shrink-0">•</span>{s}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      {data.sentiment_summary?.notable_moments?.length > 0 && (
        <div className="glass-panel p-5">
          <h3 className="text-sm font-bold text-text-primary mb-3">Notable Sentiment Moments</h3>
          <div className="space-y-2">
            {data.sentiment_summary.notable_moments.map((m, i) => (
              <div key={i} className="flex items-start gap-3 p-3 rounded-lg bg-white/5">
                <span className="text-xs font-mono text-brand shrink-0 mt-0.5">{m.timestamp}</span>
                <p className="text-sm text-text-secondary">{m.observation}</p>
              </div>
            ))}
          </div>
          <div className="flex gap-4 mt-4 pt-4 border-t border-white/10">
            <div>
              <span className="text-xs text-text-secondary">Overall</span>
              <div className="mt-1"><SentimentBadge sentiment={data.sentiment_summary.overall} /></div>
            </div>
            {data.sentiment_summary.client_sentiment && (
              <div>
                <span className="text-xs text-text-secondary">Client</span>
                <div className="mt-1"><SentimentBadge sentiment={data.sentiment_summary.client_sentiment} /></div>
              </div>
            )}
          </div>
        </div>
      )}

      {data.action_items?.length > 0 && (
        <div className="glass-panel p-5">
          <h3 className="text-sm font-bold text-text-primary mb-3">Action Items</h3>
          <div className="space-y-2">
            {data.action_items.map((item, i) => (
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
    </div>
  );
}

// ── Call list + collated overview ─────────────────────────────────────────────

const GRADE_COLORS = {
  Excellent: { bar: 'bg-green-500', text: 'text-green-400' },
  Good:      { bar: 'bg-blue-500',  text: 'text-blue-400' },
  Fair:      { bar: 'bg-amber-500', text: 'text-amber-400' },
  Poor:      { bar: 'bg-red-500',   text: 'text-red-400' },
  Critical:  { bar: 'bg-red-700',   text: 'text-red-300' },
};
const GRADE_ORDER = ['Excellent', 'Good', 'Fair', 'Poor', 'Critical'];

function CallList({ data, onSelectCall }) {
  if (!data?.calls?.length) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-text-secondary">No service call audits available.</p>
      </div>
    );
  }

  const { collated, calls } = data;

  return (
    <div className="space-y-6">
      {/* KPI row */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
        <div className="glass-panel p-5">
          <p className="text-text-secondary text-xs mb-1">Total Calls</p>
          <p className="text-3xl font-black text-text-primary">{collated.total_calls}</p>
        </div>
        <div className="glass-panel p-5">
          <p className="text-text-secondary text-xs mb-1">Avg Score</p>
          <p className="text-3xl font-black text-text-primary">{collated.average_percentage}%</p>
        </div>
        {Object.entries(collated.sentiment_distribution ?? {}).map(([s, n]) => (
          <div key={s} className="glass-panel p-5">
            <p className="text-text-secondary text-xs mb-1">{s}</p>
            <p className={`text-3xl font-black ${s === 'Positive' ? 'text-green-400' : s === 'Negative' ? 'text-red-400' : 'text-text-primary'}`}>{n}</p>
            <p className="text-xs text-text-secondary mt-1">sentiment</p>
          </div>
        ))}
        {collated.auto_fail_count > 0 && (
          <div className="glass-panel p-5">
            <p className="text-text-secondary text-xs mb-1">Auto-Fails</p>
            <p className="text-3xl font-black text-red-400">{collated.auto_fail_count}</p>
          </div>
        )}
      </div>

      {/* Grade distribution */}
      <div className="glass-panel p-6">
        <h2 className="text-lg font-bold text-text-primary mb-4">Grade Distribution</h2>
        <div className="space-y-3">
          {GRADE_ORDER
            .filter(g => (collated.grade_distribution?.[g] ?? 0) > 0)
            .map(g => {
              const count = collated.grade_distribution[g];
              const pct = Math.round((count / collated.total_calls) * 100);
              const { bar, text } = GRADE_COLORS[g] ?? { bar: 'bg-white/30', text: 'text-text-secondary' };
              return (
                <div key={g}>
                  <div className="flex justify-between text-sm mb-1">
                    <span className={`font-medium ${text}`}>{g}</span>
                    <span className="text-text-primary font-semibold">{count} / {collated.total_calls}</span>
                  </div>
                  <div className="h-2 rounded-full bg-white/10">
                    <div className={`h-2 rounded-full ${bar}`} style={{ width: `${pct}%`, transition: 'width 0.6s ease' }} />
                  </div>
                </div>
              );
            })}
        </div>
      </div>

      {/* Call cards */}
      <div>
        <h2 className="text-lg font-bold text-text-primary mb-4">All Calls</h2>
        <div className="space-y-3">
          {calls.map((call) => {
            const name     = call.call_name || call.video_id || 'Service Call';
            const pct      = call.percentage ?? 0;
            const grade    = call.grade ?? 'N/A';
            const { text: gradeText, bar: barColor } = GRADE_COLORS[grade] ?? { text: 'text-text-secondary', bar: 'bg-white/30' };
            const date     = call.audited_at ? new Date(call.audited_at).toLocaleDateString() : '—';
            const sentiment = call.sentiment_summary?.overall;
            const autoFail  = (call.scores ?? []).some(s => s.auto_fail_triggered);

            return (
              <button
                key={call.video_id}
                onClick={() => onSelectCall(call)}
                className="w-full text-left glass-panel p-4 hover:bg-white/5 transition-colors group"
              >
                <div className="flex items-start gap-4">
                  {/* Score */}
                  <div className="shrink-0 flex flex-col items-center justify-center w-14">
                    <span className={`text-xl font-black ${gradeText}`}>{pct}%</span>
                    <span className={`text-xs font-semibold ${gradeText}`}>{grade}</span>
                  </div>

                  {/* Info */}
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-semibold text-text-primary truncate group-hover:text-white transition-colors">{name}</p>
                    <p className="text-xs text-text-secondary mt-0.5 line-clamp-1">{call.call_summary}</p>
                    <div className="flex items-center gap-3 mt-2 flex-wrap">
                      <span className="text-xs text-text-secondary">{date}</span>
                      {sentiment && <SentimentBadge sentiment={sentiment} />}
                      {autoFail && (
                        <span className="px-1.5 py-0.5 rounded text-xs font-semibold bg-red-500/20 text-red-400 border border-red-500/30">Auto-Fail</span>
                      )}
                      <span className="text-xs text-text-secondary">{call.total_score_awarded ?? '—'} / {call.total_max_score ?? '—'} pts</span>
                    </div>
                  </div>

                  {/* Score bar */}
                  <div className="hidden sm:flex flex-col justify-center shrink-0 w-28 gap-1">
                    <div className="h-1.5 rounded-full bg-white/10">
                      <div className={`h-1.5 rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                    </div>
                  </div>

                  {/* Arrow */}
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="shrink-0 text-text-secondary group-hover:text-text-primary transition-colors mt-1">
                    <polyline points="9 18 15 12 9 6"/>
                  </svg>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

// ── Perform Audit Modal ───────────────────────────────────────────────────────

function StepBadge({ n, done, active }) {
  return (
    <span className={`w-5 h-5 rounded-full text-xs font-bold flex items-center justify-center shrink-0
      ${done  ? 'bg-green-500 text-white' :
        active ? 'bg-brand text-white' :
                 'bg-white/10 text-text-secondary'}`}>
      {done ? (
        <svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
      ) : n}
    </span>
  );
}

function PerformAuditModal({ onClose }) {
  const today = new Date().toISOString().split('T')[0];
  const [date, setDate] = useState(today);
  const [status, setStatus] = useState('idle'); // idle | loading | success | error
  const [result, setResult] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  async function handleFetch() {
    setStatus('loading');
    setResult(null);
    setErrorMsg('');
    try {
      const res = await qaClient.post('/api/calendar/fetch-events', { date });
      setResult(res.data);
      setStatus('success');
    } catch (err) {
      setErrorMsg(err?.response?.data?.message || err.message || 'Unknown error');
      setStatus('error');
    }
  }

  const isLoading = status === 'loading';
  const isSuccess = status === 'success' && result;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div className="glass-panel w-full max-w-lg mx-4 p-6 space-y-5 max-h-[90vh] overflow-y-auto">

        {/* Header */}
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-text-primary">Perform Audit</h2>
          <button onClick={onClose} className="text-text-secondary hover:text-text-primary transition-colors">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>

        {/* Date picker */}
        <div className="space-y-1.5">
          <label className="text-xs text-text-secondary font-medium">Select Date</label>
          <input
            type="date"
            value={date}
            onChange={e => setDate(e.target.value)}
            disabled={isLoading}
            className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 disabled:opacity-50"
          />
        </div>

        {/* Pipeline steps — shown while loading or after success */}
        {(isLoading || isSuccess) && (
          <div className="space-y-2">
            {/* Step 1 */}
            <div className="flex items-start gap-3 p-3 rounded-lg bg-white/5">
              <StepBadge n={1} done={isSuccess} active={isLoading} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-text-primary">Fetch Calendar Events</p>
                {isSuccess && (
                  <div className="mt-1 space-y-0.5">
                    {result.per_user_stats.map(s => (
                      <p key={s.user} className="text-xs text-text-secondary">
                        {s.user.split('@')[0]}: {s.total_fetched} fetched →{' '}
                        <span className="text-text-primary font-medium">{s.matched} active</span>
                      </p>
                    ))}
                  </div>
                )}
                {isLoading && <p className="text-xs text-text-secondary mt-0.5">Querying calendarView for both users...</p>}
              </div>
              {isLoading && <div className="w-4 h-4 rounded-full border-2 border-white/20 border-t-brand animate-spin shrink-0 mt-0.5" />}
            </div>

            {/* Step 2 */}
            <div className="flex items-start gap-3 p-3 rounded-lg bg-white/5">
              <StepBadge n={2} done={isSuccess} active={isLoading} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-text-primary">Resolve Teams Meetings</p>
                {isSuccess && (
                  <p className="text-xs text-text-secondary mt-0.5">
                    {result.total_meetings} of {result.total_events} event{result.total_events !== 1 ? 's' : ''} resolved via /onlineMeetings
                  </p>
                )}
                {isLoading && <p className="text-xs text-text-secondary mt-0.5">Resolving joinUrls → meeting IDs...</p>}
              </div>
              {isLoading && <div className="w-4 h-4 rounded-full border-2 border-white/20 border-t-brand animate-spin shrink-0 mt-0.5" />}
            </div>

            {/* Step 3 */}
            <div className="flex items-start gap-3 p-3 rounded-lg bg-white/5">
              <StepBadge n={3} done={isSuccess} active={isLoading} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-text-primary">Fetch Recordings &amp; Transcripts</p>
                {isSuccess && (
                  <p className="text-xs text-text-secondary mt-0.5">
                    {result.total_recordings ?? 0} recording{(result.total_recordings ?? 0) !== 1 ? 's' : ''} &amp;{' '}
                    {result.total_transcripts ?? 0} transcript{(result.total_transcripts ?? 0) !== 1 ? 's' : ''} found
                  </p>
                )}
                {isLoading && <p className="text-xs text-text-secondary mt-0.5">Querying /recordings &amp; /transcripts per meeting...</p>}
              </div>
              {isLoading && <div className="w-4 h-4 rounded-full border-2 border-white/20 border-t-brand animate-spin shrink-0 mt-0.5" />}
            </div>
          </div>
        )}

        {/* Results */}
        {isSuccess && (
          <div className="space-y-3">
            {/* Events list */}
            {result.events?.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold text-text-secondary uppercase tracking-wider">
                  {result.total_events} Calendar Event{result.total_events !== 1 ? 's' : ''}
                </p>
                <div className="space-y-1 max-h-28 overflow-y-auto">
                  {result.events.map(evt => (
                    <div key={evt.id} className="flex items-center gap-2 text-xs text-text-secondary">
                      <span className="text-green-500 shrink-0">•</span>
                      <span className="truncate flex-1">{evt.subject || '(no subject)'}</span>
                      <span className="shrink-0 text-text-secondary/60">{(evt.start?.dateTime || '').slice(11, 16)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Recordings per meeting */}
            {result.recordings_data?.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold text-text-secondary uppercase tracking-wider">
                  Recordings &amp; Transcripts
                </p>
                <div className="space-y-2 max-h-52 overflow-y-auto">
                  {result.recordings_data.map(m => (
                    <div key={m.meeting_id} className="rounded-lg bg-white/5 px-3 py-2.5 space-y-1">
                      <p className="text-xs font-medium text-text-primary truncate">{m.event_subject || '(no subject)'}</p>
                      <div className="flex gap-4">
                        <div className="flex items-center gap-1.5">
                          <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${m.recordings.length > 0 ? 'bg-green-500' : 'bg-white/20'}`} />
                          <span className="text-xs text-text-secondary">
                            {m.recordings.length} recording{m.recordings.length !== 1 ? 's' : ''}
                          </span>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${m.transcripts.length > 0 ? 'bg-blue-400' : 'bg-white/20'}`} />
                          <span className="text-xs text-text-secondary">
                            {m.transcripts.length} transcript{m.transcripts.length !== 1 ? 's' : ''}
                          </span>
                        </div>
                      </div>
                      {m.recordings.map(r => (
                        <p key={r.id} className="text-xs font-mono text-text-secondary/60 truncate pl-1">
                          rec: {r.id}
                        </p>
                      ))}
                      {m.transcripts.map(t => (
                        <p key={t.id} className="text-xs font-mono text-text-secondary/60 truncate pl-1">
                          trx: {t.id}
                        </p>
                      ))}
                      {m.error && (
                        <p className="text-xs text-red-400 truncate">Error: {m.error}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            <p className="text-xs text-text-secondary">
              Saved → calendar_events_{result.date}.json, calendar_meetings_{result.date}.json, calendar_recordings_{result.date}.json
            </p>
          </div>
        )}

        {/* Error */}
        {status === 'error' && (
          <div className="rounded-lg bg-red-500/10 border border-red-500/20 p-4">
            <p className="text-sm text-red-400 font-semibold">Error</p>
            <p className="text-xs text-text-secondary mt-1">{errorMsg}</p>
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-3 pt-1">
          <button
            onClick={handleFetch}
            disabled={!date || isLoading}
            className="flex-1 flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-brand text-white text-sm font-semibold hover:bg-brand/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {isLoading ? (
              <>
                <div className="w-4 h-4 rounded-full border-2 border-white/30 border-t-white animate-spin" />
                Fetching...
              </>
            ) : isSuccess ? 'Fetch Again' : 'Fetch Events'}
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-sm text-text-secondary hover:text-text-primary border border-white/10 hover:border-white/20 transition-colors"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Page root ─────────────────────────────────────────────────────────────────

export default function ServiceCallQAPage() {
  const [data, setData] = useState(null);
  const [selectedCall, setSelectedCall] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showAuditModal, setShowAuditModal] = useState(false);

  useEffect(() => {
    qaClient.get('/dashboard/service-call')
      .then(res => setData(res.data))
      .catch(err => console.error('Failed to load service call data:', err))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <div className="flex items-start justify-between gap-4 mb-0">
        <QAHeader activeMode="service-call-qa" />
        {!selectedCall && (
          <button
            onClick={() => setShowAuditModal(true)}
            className="shrink-0 flex items-center gap-2 px-4 py-2 rounded-lg bg-brand text-white text-sm font-semibold hover:bg-brand/90 transition-colors mt-1"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            Perform Audit
          </button>
        )}
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : selectedCall ? (
        <CallDetail data={selectedCall} onBack={() => setSelectedCall(null)} />
      ) : (
        <CallList data={data} onSelectCall={setSelectedCall} />
      )}

      {showAuditModal && <PerformAuditModal onClose={() => setShowAuditModal(false)} />}
    </div>
  );
}
