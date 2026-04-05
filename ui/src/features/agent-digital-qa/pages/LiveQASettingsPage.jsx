import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

/* ── Toggle switch ───────────────────────────────────────────── */
function Toggle({ enabled, onChange }) {
  return (
    <button onClick={() => onChange(!enabled)}
      className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors ${enabled ? 'bg-brand' : 'bg-white/20'}`}>
      <span className={`inline-block h-3.5 w-3.5 rounded-full bg-white shadow transition-transform ${enabled ? 'translate-x-[18px]' : 'translate-x-[3px]'}`} />
    </button>
  );
}

export default function LiveQASettingsPage() {
  const navigate = useNavigate();
  const [boards, setBoards] = useState([]);
  const [params, setParams] = useState([]);
  const [prompt, setPrompt] = useState('');
  const [originalPrompt, setOriginalPrompt] = useState('');
  const [newBoard, setNewBoard] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [promptSaving, setPromptSaving] = useState(false);
  const [activeTab, setActiveTab] = useState('boards');
  const [toast, setToast] = useState(null);

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  useEffect(() => {
    Promise.all([
      qaClient.get('/live-qa/config/boards'),
      qaClient.get('/live-qa/config/parameters'),
      qaClient.get('/live-qa/config/prompt'),
    ]).then(([bRes, pRes, prRes]) => {
      setBoards(bRes.data);
      setParams(pRes.data);
      setPrompt(prRes.data.prompt_template);
      setOriginalPrompt(prRes.data.prompt_template);
    }).catch(err => console.error('Failed to load config:', err))
      .finally(() => setLoading(false));
  }, []);

  const toggleBoard = async (boardName, enabled) => {
    try {
      await qaClient.post('/live-qa/config/boards', { board_name: boardName, is_enabled: enabled });
      setBoards(boards.map(b => b.board_name === boardName ? { ...b, is_enabled: enabled } : b));
      showToast(`${boardName} ${enabled ? 'enabled' : 'disabled'}`);
    } catch { showToast('Failed to update board', 'error'); }
  };

  const addBoard = async () => {
    const name = newBoard.trim();
    if (!name) return;
    try {
      const res = await qaClient.post('/live-qa/config/boards', { board_name: name, is_enabled: true });
      setBoards([...boards, res.data]);
      setNewBoard('');
      showToast(`Added "${name}"`);
    } catch { showToast('Failed to add board', 'error'); }
  };

  const removeBoard = async (boardName) => {
    if (!confirm(`Remove "${boardName}" from Live QA?`)) return;
    try {
      await qaClient.delete(`/live-qa/config/boards/${encodeURIComponent(boardName)}`);
      setBoards(boards.filter(b => b.board_name !== boardName));
      showToast(`Removed "${boardName}"`);
    } catch { showToast('Failed to remove board', 'error'); }
  };

  const updateParam = async (category, field, value) => {
    const body = {};
    body[field] = value;
    try {
      const res = await qaClient.put(`/live-qa/config/parameters/${category}`, body);
      setParams(params.map(p => p.category === category ? res.data : p));
    } catch { showToast('Failed to update parameter', 'error'); }
  };

  const savePrompt = async () => {
    setPromptSaving(true);
    try {
      const res = await qaClient.put('/live-qa/config/prompt', { prompt_template: prompt });
      setOriginalPrompt(res.data.prompt_template);
      showToast('Prompt template saved');
    } catch (err) {
      showToast(err?.response?.data?.detail || 'Failed to save prompt', 'error');
    } finally { setPromptSaving(false); }
  };

  const tabs = [
    { key: 'boards',       label: 'Boards',        icon: '📋' },
    { key: 'parameters',   label: 'Parameters',    icon: '🎯' },
    { key: 'prompt',       label: 'QA Prompt',     icon: '🤖' },
  ];

  const severityOptions = ['critical', 'warning', 'info'];

  return (
    <div className="p-8 pb-20 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div className="flex items-center gap-4">
          <button onClick={() => navigate('/agents/agent-digital-qa/live-qa')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors border border-white/10">
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="15 18 9 12 15 6" /></svg>
            Back
          </button>
          <div>
            <h1 className="text-2xl font-black text-text-primary">Live QA Configuration</h1>
            <p className="text-text-secondary text-sm mt-0.5">Manage boards, parameters, and AI prompt for live ticket analysis</p>
          </div>
        </div>
      </div>

      {/* Toast */}
      {toast && (
        <div className={`fixed top-6 right-6 z-50 px-4 py-3 rounded-xl shadow-2xl text-sm font-semibold border animate-in slide-in-from-right ${
          toast.type === 'error' ? 'bg-red-500/20 text-red-400 border-red-500/30' : 'bg-green-500/20 text-green-400 border-green-500/30'
        }`}>{toast.msg}</div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
        </div>
      ) : (
        <>
          {/* Tab bar */}
          <div className="flex items-center gap-1 mb-8 bg-white/5 rounded-xl p-1">
            {tabs.map(t => (
              <button key={t.key} onClick={() => setActiveTab(t.key)}
                className={`flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold transition-all ${
                  activeTab === t.key ? 'bg-white/10 text-text-primary shadow' : 'text-text-secondary hover:text-text-primary'
                }`}>
                <span>{t.icon}</span> {t.label}
              </button>
            ))}
          </div>

          {/* ── Boards Tab ─────────────────────────────────────────── */}
          {activeTab === 'boards' && (
            <div className="space-y-4">
              <div className="glass-panel p-6">
                <h3 className="text-lg font-bold text-text-primary mb-1">Enabled Boards</h3>
                <p className="text-text-secondary text-sm mb-5">
                  Choose which HaloPSA boards/teams should have their open tickets analysed in real time.
                </p>

                {boards.length === 0 ? (
                  <p className="text-text-secondary text-sm py-4">No boards configured yet.</p>
                ) : (
                  <div className="space-y-2">
                    {boards.map(b => (
                      <div key={b.board_name} className="flex items-center justify-between p-4 rounded-xl bg-white/5 hover:bg-white/8 transition-colors">
                        <div className="flex items-center gap-3">
                          <Toggle enabled={b.is_enabled} onChange={(v) => toggleBoard(b.board_name, v)} />
                          <span className={`text-sm font-semibold ${b.is_enabled ? 'text-text-primary' : 'text-text-secondary'}`}>
                            {b.board_name}
                          </span>
                        </div>
                        <button onClick={() => removeBoard(b.board_name)}
                          className="text-red-400/60 hover:text-red-400 transition-colors text-sm">
                          Remove
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                {/* Add new board */}
                <div className="flex items-center gap-3 mt-5">
                  <input value={newBoard} onChange={e => setNewBoard(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && addBoard()}
                    placeholder="Enter board/team name exactly as in HaloPSA"
                    className="flex-1 px-4 py-2.5 rounded-xl bg-white/5 border border-white/10 text-text-primary text-sm placeholder:text-text-secondary/50 focus:outline-none focus:border-brand/50"
                  />
                  <button onClick={addBoard}
                    className="px-5 py-2.5 rounded-xl bg-brand/90 hover:bg-brand text-white text-sm font-semibold transition-colors shrink-0">
                    Add Board
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* ── Parameters Tab ─────────────────────────────────────── */}
          {activeTab === 'parameters' && (
            <div className="glass-panel p-6">
              <h3 className="text-lg font-bold text-text-primary mb-1">Flag Categories</h3>
              <p className="text-text-secondary text-sm mb-5">
                Enable or disable specific compliance checks and set their default severity level.
              </p>
              <div className="space-y-2">
                {params.map(p => (
                  <div key={p.category} className={`flex items-center justify-between p-4 rounded-xl transition-colors ${p.is_enabled ? 'bg-white/5' : 'bg-white/2 opacity-60'}`}>
                    <div className="flex items-center gap-3 flex-1 min-w-0">
                      <Toggle enabled={p.is_enabled} onChange={(v) => updateParam(p.category, 'is_enabled', v)} />
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-text-primary">{p.display_name}</p>
                        <p className="text-xs text-text-secondary truncate">{p.description}</p>
                      </div>
                    </div>
                    <select value={p.default_severity}
                      onChange={e => updateParam(p.category, 'default_severity', e.target.value)}
                      className="ml-4 px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-text-primary text-xs font-semibold focus:outline-none focus:border-brand/50 cursor-pointer"
                    >
                      {severityOptions.map(s => (
                        <option key={s} value={s} className="bg-gray-900">{s.charAt(0).toUpperCase() + s.slice(1)}</option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ── Prompt Tab ─────────────────────────────────────────── */}
          {activeTab === 'prompt' && (
            <div className="glass-panel p-6">
              <h3 className="text-lg font-bold text-text-primary mb-1">QA Analysis Prompt</h3>
              <p className="text-text-secondary text-sm mb-4">
                Customise the prompt sent to GPT-4o for each ticket's compliance analysis. The <code className="text-brand">{'{ticket_json}'}</code> placeholder
                will be replaced with the actual ticket data.
              </p>

              <textarea
                value={prompt}
                onChange={e => setPrompt(e.target.value)}
                rows={22}
                className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-text-primary text-sm font-mono leading-relaxed resize-y focus:outline-none focus:border-brand/50 placeholder:text-text-secondary/30"
                placeholder="Enter your AI analysis prompt..."
              />

              <div className="flex items-center justify-between mt-4">
                <div className="flex items-center gap-2">
                  {prompt !== originalPrompt && (
                    <span className="text-amber-400 text-xs font-semibold">● Unsaved changes</span>
                  )}
                </div>
                <div className="flex items-center gap-3">
                  <button onClick={() => setPrompt(originalPrompt)} disabled={prompt === originalPrompt}
                    className="px-4 py-2 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors disabled:opacity-30">
                    Discard
                  </button>
                  <button onClick={savePrompt} disabled={promptSaving || prompt === originalPrompt}
                    className="px-5 py-2 rounded-lg bg-brand/90 hover:bg-brand text-white text-sm font-semibold transition-colors disabled:opacity-40 flex items-center gap-2">
                    {promptSaving ? <><span className="animate-spin inline-block w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full" /> Saving...</> : 'Save Prompt'}
                  </button>
                </div>
              </div>

              {/* Help */}
              <div className="mt-6 p-4 rounded-xl bg-white/3 border border-white/5">
                <h4 className="text-xs font-bold text-text-primary mb-2">Prompt Tips</h4>
                <ul className="text-xs text-text-secondary space-y-1.5">
                  <li>• Use <code className="text-brand">{'{ticket_json}'}</code> exactly once — it will be replaced with the ticket data JSON</li>
                  <li>• The AI must return a JSON object with <code className="text-brand">flags</code>, <code className="text-brand">overall_health</code>, and <code className="text-brand">health_summary</code></li>
                  <li>• Each flag must have: <code className="text-brand">category</code>, <code className="text-brand">severity</code>, <code className="text-brand">title</code>, <code className="text-brand">detail</code>, <code className="text-brand">field_reference</code></li>
                  <li>• Valid severities: <code className="text-red-400">critical</code>, <code className="text-amber-400">warning</code>, <code className="text-sky-400">info</code></li>
                  <li>• Valid health values: <code className="text-red-400">critical</code>, <code className="text-amber-400">at_risk</code>, <code className="text-green-400">healthy</code></li>
                </ul>
              </div>
            </div>
          )}

        </>
      )}
    </div>
  );
}
