import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

function GradeBar({ dist, total }) {
  const segments = [
    { key: 'Excellent', color: 'bg-green-500' },
    { key: 'Good',      color: 'bg-blue-500' },
    { key: 'Fair',      color: 'bg-amber-500' },
    { key: 'Poor',      color: 'bg-orange-500' },
    { key: 'Critical',  color: 'bg-red-500' },
  ];
  return (
    <div className="flex h-2 rounded-full overflow-hidden bg-white/10 gap-px">
      {segments.map(({ key, color }) => {
        const pct = total > 0 ? ((dist[key] ?? 0) / total) * 100 : 0;
        return pct > 0 ? (
          <div key={key} className={`${color} h-full`} style={{ width: `${pct}%` }} title={`${key}: ${dist[key]}`} />
        ) : null;
      })}
    </div>
  );
}

function ScoreBadge({ score }) {
  const color =
    score >= 90 ? 'text-green-400' :
    score >= 75 ? 'text-blue-400' :
    score >= 60 ? 'text-amber-400' :
    score >= 40 ? 'text-orange-400' :
    'text-red-400';
  return <span className={`text-2xl font-black ${color}`}>{score}%</span>;
}

export default function BoardsPage() {
  const navigate = useNavigate();
  const [boards, setBoards] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    qaClient.get('/boards')
      .then(res => setBoards(res.data))
      .catch(err => console.error('Failed to load boards:', err))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
      </div>
    );
  }

  return (
    <div className="p-8 pb-20 max-w-6xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
        <div>
          <button
            onClick={() => navigate('/agents/agent-digital-qa')}
            className="text-text-secondary hover:text-text-primary transition-colors text-sm mb-2 block"
          >
            ← Dashboard
          </button>
          <h1 className="text-3xl font-black text-text-primary">Boards</h1>
          <p className="text-text-secondary mt-1">Audit results grouped by team. Click a board to drill into engineer performance.</p>
        </div>
      </div>

      {!boards.length ? (
        <div className="text-center py-20 glass-panel">
          <p className="text-text-secondary">No audit data yet. Run an AI audit first.</p>
          <button
            onClick={() => navigate('/agents/agent-digital-qa')}
            className="mt-4 text-brand hover:opacity-80 transition-opacity text-sm"
          >
            ← Back to Dashboard
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          {boards.map(board => (
            <div
              key={board.board_name}
              onClick={() => navigate(`/agents/agent-digital-qa/boards/${encodeURIComponent(board.board_name)}`)}
              className="glass-panel p-6 cursor-pointer hover:border-brand/40 transition-all group"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="flex-1 min-w-0">
                  <h2 className="text-lg font-bold text-text-primary group-hover:text-brand transition-colors truncate">
                    {board.board_name}
                  </h2>
                  <p className="text-text-secondary text-sm mt-0.5">
                    {board.total_audits} audit{board.total_audits !== 1 ? 's' : ''}
                  </p>
                </div>
                <ScoreBadge score={board.average_score} />
              </div>

              <GradeBar dist={board.grade_distribution} total={board.total_audits} />

              <div className="flex gap-4 mt-3 text-xs text-text-secondary">
                {Object.entries(board.grade_distribution)
                  .filter(([, count]) => count > 0)
                  .map(([grade, count]) => (
                    <span key={grade}>{grade}: <span className="text-text-primary font-semibold">{count}</span></span>
                  ))}
              </div>

              <div className="mt-4 text-brand text-sm font-medium group-hover:opacity-80 transition-opacity">
                View engineers →
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
