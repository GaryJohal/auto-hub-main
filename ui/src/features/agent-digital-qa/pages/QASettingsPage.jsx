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

// ══════════════════════════════════════════════════════════════════════════════
// Section: Ticket QA Settings
// ══════════════════════════════════════════════════════════════════════════════

function TicketQASection() {
  // ── Parameters ──
  const [parameters, setParameters] = useState([]);
  const [paramLoading, setParamLoading] = useState(true);
  const [paramSaving, setParamSaving] = useState(false);
  const [paramError, setParamError] = useState(null);
  const [paramSuccess, setParamSuccess] = useState(null);

  // ── Coaching config ──
  const [coachingThreshold, setCoachingThreshold] = useState(50);
  const [criticalParams, setCriticalParams] = useState('P3,P5,P17');
  const [minZeroParams, setMinZeroParams] = useState(3);
  const [coachingLoading, setCoachingLoading] = useState(true);
  const [coachingSaving, setCoachingSaving] = useState(false);
  const [coachingOriginal, setCoachingOriginal] = useState({});
  const [coachingMsg, setCoachingMsg] = useState(null);

  // ── Upsell prompt ──
  const [upsellPrompt, setUpsellPrompt] = useState('');
  const [originalUpsellPrompt, setOriginalUpsellPrompt] = useState('');
  const [upsellLoading, setUpsellLoading] = useState(true);
  const [upsellSaving, setUpsellSaving] = useState(false);
  const [upsellMsg, setUpsellMsg] = useState(null);

  // ── Boards (fixed whitelist) ──
  const [tqaBoards, setTqaBoards] = useState([]);
  const [tqaBoardsLoading, setTqaBoardsLoading] = useState(true);
  const [tqaBoardsMsg, setTqaBoardsMsg] = useState(null);

  // ── Global config ──
  const [tqaGlobal, setTqaGlobal] = useState({ auto_audit_enabled: true, upsell_enabled: true });
  const [tqaGlobalLoading, setTqaGlobalLoading] = useState(true);
  const [tqaGlobalSaving, setTqaGlobalSaving] = useState(false);
  const [tqaGlobalMsg, setTqaGlobalMsg] = useState(null);

  const [activeTab, setActiveTab] = useState('boards');

  useEffect(() => {
    qaClient.get('/parameters')
      .then(res => setParameters(res.data.parameters.map(p => ({
        id: p.id, name: p.name, max_score: p.max_score,
        description: p.description || p.weight_rationale || '',
      }))))
      .catch(() => setParamError('Failed to load parameters.'))
      .finally(() => setParamLoading(false));

    qaClient.get('/ticket-qa/config/coaching')
      .then(res => {
        setCoachingThreshold(res.data.coaching_threshold);
        setCriticalParams(res.data.critical_params.join(','));
        setMinZeroParams(res.data.min_zero_params);
        setCoachingOriginal(res.data);
      })
      .catch(() => {})
      .finally(() => setCoachingLoading(false));

    qaClient.get('/ticket-qa/config/upsell-prompt')
      .then(res => {
        setUpsellPrompt(res.data.prompt_template);
        setOriginalUpsellPrompt(res.data.prompt_template);
      })
      .catch(() => {})
      .finally(() => setUpsellLoading(false));

    qaClient.get('/ticket-qa/config/boards')
      .then(res => setTqaBoards(res.data))
      .catch(() => setTqaBoardsMsg({ type: 'error', text: 'Failed to load boards.' }))
      .finally(() => setTqaBoardsLoading(false));

    qaClient.get('/ticket-qa/config/global')
      .then(res => setTqaGlobal(res.data))
      .catch(() => {})
      .finally(() => setTqaGlobalLoading(false));
  }, []);

  const paramTotal = parameters.reduce((sum, p) => sum + (p.max_score || 0), 0);

  const saveParams = async () => {
    if (paramTotal !== 100) { setParamError(`Scores must sum to 100. Current: ${paramTotal}`); return; }
    setParamSaving(true); setParamError(null); setParamSuccess(null);
    try {
      await qaClient.put('/parameters', { parameters: parameters.map(p => ({ ...p, weight_rationale: p.description })) });
      setParamSuccess('Parameters saved.');
    } catch (err) { setParamError(err?.response?.data?.detail || 'Failed to save.'); }
    finally { setParamSaving(false); }
  };

  const saveCoaching = async () => {
    setCoachingSaving(true); setCoachingMsg(null);
    try {
      const res = await qaClient.put('/ticket-qa/config/coaching', {
        coaching_threshold: coachingThreshold,
        critical_params: criticalParams.split(',').map(s => s.trim()).filter(Boolean),
        min_zero_params: minZeroParams,
      });
      setCoachingOriginal(res.data);
      setCoachingMsg({ type: 'success', text: 'Coaching config saved.' });
    } catch (err) {
      setCoachingMsg({ type: 'error', text: err?.response?.data?.detail || 'Failed to save.' });
    } finally { setCoachingSaving(false); }
  };

  const coachingDirty = (
    coachingThreshold !== coachingOriginal.coaching_threshold ||
    criticalParams !== (coachingOriginal.critical_params || []).join(',') ||
    minZeroParams !== coachingOriginal.min_zero_params
  );

  const saveUpsell = async () => {
    setUpsellSaving(true); setUpsellMsg(null);
    try {
      const res = await qaClient.put('/ticket-qa/config/upsell-prompt', { prompt_template: upsellPrompt });
      setOriginalUpsellPrompt(res.data.prompt_template);
      setUpsellMsg({ type: 'success', text: 'Upsell prompt saved.' });
    } catch (err) {
      setUpsellMsg({ type: 'error', text: err?.response?.data?.detail || 'Failed to save.' });
    } finally { setUpsellSaving(false); }
  };

  const toggleTqaBoard = async (boardName, enabled) => {
    try {
      const res = await qaClient.put(`/ticket-qa/config/boards/${encodeURIComponent(boardName)}`, { is_enabled: enabled });
      setTqaBoards(prev => prev.map(b => b.board_name === boardName ? { ...b, is_enabled: res.data.is_enabled } : b));
      const msg = { type: 'success', text: `${boardName} ${enabled ? 'enabled' : 'disabled'}` };
      setTqaBoardsMsg(msg);
      setTimeout(() => setTqaBoardsMsg(null), 3000);
    } catch {
      setTqaBoardsMsg({ type: 'error', text: 'Failed to update board.' });
    }
  };

  const saveTqaGlobal = async () => {
    setTqaGlobalSaving(true); setTqaGlobalMsg(null);
    try {
      const res = await qaClient.put('/ticket-qa/config/global', tqaGlobal);
      setTqaGlobal(res.data);
      setTqaGlobalMsg({ type: 'success', text: 'Global settings saved.' });
    } catch (err) {
      setTqaGlobalMsg({ type: 'error', text: err?.response?.data?.detail || 'Failed to save.' });
    } finally { setTqaGlobalSaving(false); }
  };

  const tabs = [
    { key: 'boards',     label: 'Boards',          icon: '📋' },
    { key: 'global',     label: 'Global Settings',  icon: '⚙️' },
    { key: 'parameters', label: 'Parameters',       icon: '📊' },
    { key: 'coaching',   label: 'Coaching',         icon: '🎓' },
    { key: 'upsell',     label: 'Upsell Prompt',    icon: '📈' },
  ];

  return (
    <div>
      <div className="flex items-center gap-1 mb-6 bg-white/5 rounded-xl p-1">
        {tabs.map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key)}
            className={`flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold transition-all ${
              activeTab === t.key ? 'bg-white/10 text-text-primary shadow' : 'text-text-secondary hover:text-text-primary'
            }`}>
            <span>{t.icon}</span> {t.label}
          </button>
        ))}
      </div>

      {/* ── Boards ── */}
      {activeTab === 'boards' && (
        <div className="glass-panel p-6">
          <h3 className="text-lg font-bold text-text-primary mb-1">Audit Boards</h3>
          <p className="text-text-secondary text-sm mb-5">
            Control which HaloPSA boards are included in closed-ticket audits. Only enabled boards will be audited when a ticket closes via webhook.
          </p>
          {tqaBoardsLoading ? (
            <div className="flex items-center justify-center h-24"><div className="animate-spin rounded-full h-7 w-7 border-b-2 border-brand" /></div>
          ) : (
            <div className="space-y-2">
              {tqaBoards.map(b => (
                <div key={b.board_name} className="flex items-center justify-between p-4 rounded-xl bg-white/5 hover:bg-white/8 transition-colors">
                  <div className="flex items-center gap-3">
                    <Toggle enabled={b.is_enabled} onChange={v => toggleTqaBoard(b.board_name, v)} />
                    <div>
                      <span className={`text-sm font-semibold ${b.is_enabled ? 'text-text-primary' : 'text-text-secondary'}`}>{b.board_name}</span>
                      {b.team_id && <span className="ml-2 text-xs text-text-secondary/50">ID {b.team_id}</span>}
                    </div>
                  </div>
                  <span className={`text-xs px-2.5 py-0.5 rounded-full font-semibold ${b.is_enabled ? 'bg-green-500/15 text-green-400' : 'bg-white/5 text-text-secondary'}`}>
                    {b.is_enabled ? 'Enabled' : 'Disabled'}
                  </span>
                </div>
              ))}
            </div>
          )}
          {tqaBoardsMsg && (
            <div className={`mt-4 px-4 py-3 rounded-lg text-sm ${tqaBoardsMsg.type === 'error' ? 'bg-red-500/10 border border-red-500/30 text-red-400' : 'bg-green-500/10 border border-green-500/30 text-green-400'}`}>{tqaBoardsMsg.text}</div>
          )}
        </div>
      )}

      {/* ── Global Settings ── */}
      {activeTab === 'global' && (
        <div className="glass-panel p-6">
          <h3 className="text-lg font-bold text-text-primary mb-1">Global Settings</h3>
          <p className="text-text-secondary text-sm mb-6">Master toggles for Ticket QA module features.</p>
          {tqaGlobalLoading ? (
            <div className="flex items-center justify-center h-24"><div className="animate-spin rounded-full h-7 w-7 border-b-2 border-brand" /></div>
          ) : (
            <div className="space-y-3">
              <div className="flex items-center justify-between p-4 rounded-xl bg-white/5">
                <div>
                  <p className="text-sm font-semibold text-text-primary">Auto-Audit on Close</p>
                  <p className="text-xs text-text-secondary mt-0.5">Automatically run a QA audit when a ticket is closed via the HaloPSA webhook.</p>
                </div>
                <Toggle enabled={tqaGlobal.auto_audit_enabled} onChange={v => setTqaGlobal(prev => ({ ...prev, auto_audit_enabled: v }))} />
              </div>
              <div className="flex items-center justify-between p-4 rounded-xl bg-white/5">
                <div>
                  <p className="text-sm font-semibold text-text-primary">Upsell Detection</p>
                  <p className="text-xs text-text-secondary mt-0.5">Run AI upsell opportunity analysis on closed tickets. Disable to reduce API costs.</p>
                </div>
                <Toggle enabled={tqaGlobal.upsell_enabled} onChange={v => setTqaGlobal(prev => ({ ...prev, upsell_enabled: v }))} />
              </div>
            </div>
          )}
          {tqaGlobalMsg && (
            <div className={`mt-4 px-4 py-3 rounded-lg text-sm ${tqaGlobalMsg.type === 'error' ? 'bg-red-500/10 border border-red-500/30 text-red-400' : 'bg-green-500/10 border border-green-500/30 text-green-400'}`}>{tqaGlobalMsg.text}</div>
          )}
          <div className="flex justify-end mt-6">
            <button onClick={saveTqaGlobal} disabled={tqaGlobalSaving || tqaGlobalLoading}
              className="px-5 py-2 rounded-lg bg-brand/90 hover:bg-brand text-white text-sm font-semibold transition-colors disabled:opacity-40 flex items-center gap-2">
              {tqaGlobalSaving ? <><span className="animate-spin inline-block w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full" /> Saving...</> : 'Save Settings'}
            </button>
          </div>
        </div>
      )}

      {/* ── Parameters ── */}
      {activeTab === 'parameters' && (
        <div>
          {paramLoading ? (
            <div className="flex items-center justify-center h-40"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand" /></div>
          ) : (
            <>
              <div className={`glass-panel p-4 mb-6 flex items-center justify-between ${paramTotal !== 100 ? 'border border-red-500/40' : 'border border-green-500/20'}`}>
                <span className="text-sm text-text-secondary">Total max score</span>
                <span className={`text-2xl font-black ${paramTotal === 100 ? 'text-green-400' : 'text-red-400'}`}>{paramTotal} / 100</span>
              </div>
              <div className="space-y-3 mb-6">
                {parameters.map(p => (
                  <div key={p.id} className="glass-panel p-4">
                    <div className="flex items-center gap-2 mb-2">
                      <span className="text-xs font-bold text-brand bg-brand/10 px-2 py-0.5 rounded">{p.id}</span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <div className="sm:col-span-2">
                        <label className="block text-xs text-text-secondary mb-1">Name</label>
                        <input type="text" value={p.name} onChange={e => { setParameters(prev => prev.map(x => x.id === p.id ? { ...x, name: e.target.value } : x)); setParamSuccess(null); }}
                          className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50" />
                      </div>
                      <div>
                        <label className="block text-xs text-text-secondary mb-1">Max Score</label>
                        <input type="number" min={0} max={100} value={p.max_score} onChange={e => { setParameters(prev => prev.map(x => x.id === p.id ? { ...x, max_score: Number(e.target.value) } : x)); setParamSuccess(null); }}
                          className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50" />
                      </div>
                    </div>
                    <div className="mt-2">
                      <label className="block text-xs text-text-secondary mb-1">Description</label>
                      <textarea rows={2} value={p.description} onChange={e => { setParameters(prev => prev.map(x => x.id === p.id ? { ...x, description: e.target.value } : x)); setParamSuccess(null); }}
                        className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 resize-none" />
                    </div>
                  </div>
                ))}
              </div>
              {paramError && <div className="mb-4 px-4 py-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{paramError}</div>}
              {paramSuccess && <div className="mb-4 px-4 py-3 rounded-lg bg-green-500/10 border border-green-500/30 text-green-400 text-sm">{paramSuccess}</div>}
              <div className="flex justify-end">
                <button onClick={saveParams} disabled={paramSaving || paramTotal !== 100}
                  className="px-6 py-2.5 rounded-lg bg-brand text-white text-sm font-semibold hover:opacity-90 transition-opacity disabled:opacity-40">
                  {paramSaving ? 'Saving…' : 'Save Parameters'}
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {/* ── Coaching Config ── */}
      {activeTab === 'coaching' && (
        <div className="glass-panel p-6">
          {coachingLoading ? (
            <div className="flex items-center justify-center h-40"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand" /></div>
          ) : (
            <>
              <div className="flex items-start gap-3 mb-6">
                <div className="w-10 h-10 rounded-xl bg-orange-500/20 flex items-center justify-center shrink-0">
                  <svg className="w-5 h-5 text-orange-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}><path strokeLinecap="round" strokeLinejoin="round" d="M4.26 10.147a60.436 60.436 0 00-.491 6.347A48.627 48.627 0 0112 20.904a48.627 48.627 0 018.232-4.41 60.46 60.46 0 00-.491-6.347m-15.482 0a50.57 50.57 0 00-2.658-.813A59.905 59.905 0 0112 3.493a59.902 59.902 0 0110.399 5.84c-.896.248-1.783.52-2.658.814m-15.482 0A50.697 50.697 0 0112 13.489a50.702 50.702 0 017.74-3.342M6.75 15a.75.75 0 100-1.5.75.75 0 000 1.5zm0 0v-3.675A55.378 55.378 0 0112 8.443m-7.007 11.55A5.981 5.981 0 006.75 15.75v-1.5" /></svg>
                </div>
                <div>
                  <h3 className="text-lg font-bold text-text-primary">Coaching Detection Thresholds</h3>
                  <p className="text-text-secondary text-sm mt-0.5">
                    Configure when coaching is flagged during closed-ticket audits. These thresholds control the "Coaching Required" KPI on the Ticket QA dashboard.
                  </p>
                </div>
              </div>

              <div className="space-y-5">
                <div>
                  <label className="block text-sm font-semibold text-text-primary mb-1">Score Threshold (%)</label>
                  <p className="text-xs text-text-secondary mb-2">
                    If a technician's overall audit score falls below this percentage, coaching is triggered.
                  </p>
                  <div className="flex items-center gap-3">
                    <input type="number" min={0} max={100} step={1} value={coachingThreshold}
                      onChange={e => setCoachingThreshold(Number(e.target.value))}
                      className="w-28 bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary font-bold focus:outline-none focus:border-orange-500/50" />
                    <span className="text-text-secondary text-sm">%</span>
                    <div className="flex-1 h-2 rounded-full bg-white/10 overflow-hidden">
                      <div className="h-full bg-gradient-to-r from-red-500 via-amber-500 to-green-500 rounded-full" style={{ width: `${coachingThreshold}%` }} />
                    </div>
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-semibold text-text-primary mb-1">Critical Parameters</label>
                  <p className="text-xs text-text-secondary mb-2">
                    If any of these parameter IDs score 0, coaching is automatically triggered regardless of overall score. Comma-separated.
                  </p>
                  <input type="text" value={criticalParams} onChange={e => setCriticalParams(e.target.value)}
                    placeholder="P3,P5,P17"
                    className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary font-mono focus:outline-none focus:border-orange-500/50" />
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {criticalParams.split(',').filter(s => s.trim()).map(p => (
                      <span key={p.trim()} className="px-2 py-0.5 rounded bg-orange-500/10 text-orange-400 text-xs font-semibold border border-orange-500/20">{p.trim()}</span>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-semibold text-text-primary mb-1">Minimum Zero-Score Parameters</label>
                  <p className="text-xs text-text-secondary mb-2">
                    If this many parameters score 0 (even if not critical), coaching is triggered.
                  </p>
                  <input type="number" min={1} max={20} value={minZeroParams} onChange={e => setMinZeroParams(Number(e.target.value))}
                    className="w-28 bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary font-bold focus:outline-none focus:border-orange-500/50" />
                </div>
              </div>

              {coachingMsg && (
                <div className={`mt-4 px-4 py-3 rounded-lg text-sm ${coachingMsg.type === 'error' ? 'bg-red-500/10 border border-red-500/30 text-red-400' : 'bg-green-500/10 border border-green-500/30 text-green-400'}`}>{coachingMsg.text}</div>
              )}

              <div className="flex items-center justify-between mt-6">
                <div>{coachingDirty && <span className="text-amber-400 text-xs font-semibold">● Unsaved changes</span>}</div>
                <button onClick={saveCoaching} disabled={coachingSaving || !coachingDirty}
                  className="px-5 py-2 rounded-lg bg-orange-600/90 hover:bg-orange-600 text-white text-sm font-semibold transition-colors disabled:opacity-40 flex items-center gap-2">
                  {coachingSaving ? <><span className="animate-spin inline-block w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full" /> Saving...</> : 'Save Coaching Config'}
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {/* ── Upsell Prompt ── */}
      {activeTab === 'upsell' && (
        <div className="glass-panel p-6">
          {upsellLoading ? (
            <div className="flex items-center justify-center h-40"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand" /></div>
          ) : (
            <>
              <div className="flex items-start gap-3 mb-4">
                <div className="w-10 h-10 rounded-xl bg-emerald-500/20 flex items-center justify-center shrink-0">
                  <svg className="w-5 h-5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}><path strokeLinecap="round" strokeLinejoin="round" d="M2.25 18L9 11.25l4.306 4.307a11.95 11.95 0 015.814-5.519l2.74-1.22m0 0l-5.94-2.28m5.94 2.28l-2.28 5.941" /></svg>
                </div>
                <div>
                  <h3 className="text-lg font-bold text-text-primary">Upsell Opportunity Prompt</h3>
                  <p className="text-text-secondary text-sm mt-0.5">
                    GPT-4o uses this prompt to identify MSP upsell and cross-sell opportunities in closed ticket audits.
                  </p>
                </div>
              </div>

              <textarea value={upsellPrompt} onChange={e => setUpsellPrompt(e.target.value)} rows={20}
                className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-text-primary text-sm font-mono leading-relaxed resize-y focus:outline-none focus:border-emerald-500/50 placeholder:text-text-secondary/30"
                placeholder="Enter your upsell opportunity detection prompt..." />

              {upsellMsg && (
                <div className={`mt-4 px-4 py-3 rounded-lg text-sm ${upsellMsg.type === 'error' ? 'bg-red-500/10 border border-red-500/30 text-red-400' : 'bg-green-500/10 border border-green-500/30 text-green-400'}`}>{upsellMsg.text}</div>
              )}

              <div className="flex items-center justify-between mt-4">
                <div>{upsellPrompt !== originalUpsellPrompt && <span className="text-amber-400 text-xs font-semibold">● Unsaved changes</span>}</div>
                <div className="flex items-center gap-3">
                  <button onClick={() => setUpsellPrompt(originalUpsellPrompt)} disabled={upsellPrompt === originalUpsellPrompt}
                    className="px-4 py-2 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors disabled:opacity-30">Discard</button>
                  <button onClick={saveUpsell} disabled={upsellSaving || upsellPrompt === originalUpsellPrompt}
                    className="px-5 py-2 rounded-lg bg-emerald-600/90 hover:bg-emerald-600 text-white text-sm font-semibold transition-colors disabled:opacity-40 flex items-center gap-2">
                    {upsellSaving ? <><span className="animate-spin inline-block w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full" /> Saving...</> : 'Save Upsell Prompt'}
                  </button>
                </div>
              </div>

              <div className="mt-6 p-4 rounded-xl bg-white/3 border border-white/5">
                <h4 className="text-xs font-bold text-text-primary mb-2">Prompt Tips</h4>
                <ul className="text-xs text-text-secondary space-y-1.5">
                  <li>• Use <code className="text-emerald-400">{'{ticket_json}'}</code> exactly once — replaced with ticket data</li>
                  <li>• AI must return JSON with <code className="text-emerald-400">upsell_opportunities</code>, <code className="text-emerald-400">has_opportunities</code>, <code className="text-emerald-400">summary</code></li>
                  <li>• Confidence: <code className="text-green-400">high</code> / <code className="text-amber-400">medium</code> / <code className="text-gray-400">low</code></li>
                </ul>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════════════════
// Section: Live QA Settings
// ══════════════════════════════════════════════════════════════════════════════

function LiveQASection() {
  const [boards, setBoards] = useState([]);
  const [params, setParams] = useState([]);
  const [prompt, setPrompt] = useState('');
  const [originalPrompt, setOriginalPrompt] = useState('');
  const [newBoard, setNewBoard] = useState('');
  const [loading, setLoading] = useState(true);
  const [promptSaving, setPromptSaving] = useState(false);
  const [activeTab, setActiveTab] = useState('boards');
  const [toast, setToast] = useState(null);

  // ── Global config ──
  const [liveGlobal, setLiveGlobal] = useState({ upsell_enabled: true });
  const [liveGlobalSaving, setLiveGlobalSaving] = useState(false);

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  useEffect(() => {
    Promise.all([
      qaClient.get('/live-qa/config/boards'),
      qaClient.get('/live-qa/config/parameters'),
      qaClient.get('/live-qa/config/prompt'),
      qaClient.get('/live-qa/config/global'),
    ]).then(([bRes, pRes, prRes, gRes]) => {
      setBoards(bRes.data);
      setParams(pRes.data);
      setPrompt(prRes.data.prompt_template);
      setOriginalPrompt(prRes.data.prompt_template);
      setLiveGlobal(gRes.data);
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

  const saveLiveGlobal = async () => {
    setLiveGlobalSaving(true);
    try {
      const res = await qaClient.put('/live-qa/config/global', liveGlobal);
      setLiveGlobal(res.data);
      showToast('Global settings saved');
    } catch (err) {
      showToast(err?.response?.data?.detail || 'Failed to save', 'error');
    } finally { setLiveGlobalSaving(false); }
  };

  const tabs = [
    { key: 'boards',     label: 'Boards',     icon: '📋' },
    { key: 'global',     label: 'Global',     icon: '⚙️' },
    { key: 'parameters', label: 'Parameters', icon: '🎯' },
    { key: 'prompt',     label: 'QA Prompt',  icon: '🤖' },
  ];

  const severityOptions = ['critical', 'warning', 'info'];

  if (loading) {
    return <div className="flex items-center justify-center h-40"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand" /></div>;
  }

  return (
    <div>
      {toast && (
        <div className={`fixed top-6 right-6 z-50 px-4 py-3 rounded-xl shadow-2xl text-sm font-semibold border animate-in slide-in-from-right ${
          toast.type === 'error' ? 'bg-red-500/20 text-red-400 border-red-500/30' : 'bg-green-500/20 text-green-400 border-green-500/30'
        }`}>{toast.msg}</div>
      )}

      <div className="flex items-center gap-1 mb-6 bg-white/5 rounded-xl p-1">
        {tabs.map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key)}
            className={`flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold transition-all ${
              activeTab === t.key ? 'bg-white/10 text-text-primary shadow' : 'text-text-secondary hover:text-text-primary'
            }`}>
            <span>{t.icon}</span> {t.label}
          </button>
        ))}
      </div>

      {/* Boards */}
      {activeTab === 'boards' && (
        <div className="glass-panel p-6">
          <h3 className="text-lg font-bold text-text-primary mb-1">Enabled Boards</h3>
          <p className="text-text-secondary text-sm mb-5">Choose which HaloPSA boards should have their open tickets analysed in real time.</p>
          {boards.length === 0 ? (
            <p className="text-text-secondary text-sm py-4">No boards configured yet.</p>
          ) : (
            <div className="space-y-2">
              {boards.map(b => (
                <div key={b.board_name} className="flex items-center justify-between p-4 rounded-xl bg-white/5 hover:bg-white/8 transition-colors">
                  <div className="flex items-center gap-3">
                    <Toggle enabled={b.is_enabled} onChange={v => toggleBoard(b.board_name, v)} />
                    <span className={`text-sm font-semibold ${b.is_enabled ? 'text-text-primary' : 'text-text-secondary'}`}>{b.board_name}</span>
                  </div>
                  <button onClick={() => removeBoard(b.board_name)} className="text-red-400/60 hover:text-red-400 transition-colors text-sm">Remove</button>
                </div>
              ))}
            </div>
          )}
          <div className="flex items-center gap-3 mt-5">
            <input value={newBoard} onChange={e => setNewBoard(e.target.value)} onKeyDown={e => e.key === 'Enter' && addBoard()}
              placeholder="Enter board/team name exactly as in HaloPSA"
              className="flex-1 px-4 py-2.5 rounded-xl bg-white/5 border border-white/10 text-text-primary text-sm placeholder:text-text-secondary/50 focus:outline-none focus:border-brand/50" />
            <button onClick={addBoard} className="px-5 py-2.5 rounded-xl bg-brand/90 hover:bg-brand text-white text-sm font-semibold transition-colors shrink-0">Add Board</button>
          </div>
        </div>
      )}

      {/* Global */}
      {activeTab === 'global' && (
        <div className="glass-panel p-6">
          <h3 className="text-lg font-bold text-text-primary mb-1">Global Settings</h3>
          <p className="text-text-secondary text-sm mb-6">Master toggles for the Live QA module features.</p>
          <div className="space-y-3">
            <div className="flex items-center justify-between p-4 rounded-xl bg-white/5">
              <div>
                <p className="text-sm font-semibold text-text-primary">Upsell Detection</p>
                <p className="text-xs text-text-secondary mt-0.5">Run AI upsell opportunity analysis during live QA scans. Disable to reduce API costs.</p>
              </div>
              <Toggle enabled={liveGlobal.upsell_enabled} onChange={v => setLiveGlobal(prev => ({ ...prev, upsell_enabled: v }))} />
            </div>
          </div>
          <div className="flex justify-end mt-6">
            <button onClick={saveLiveGlobal} disabled={liveGlobalSaving}
              className="px-5 py-2 rounded-lg bg-brand/90 hover:bg-brand text-white text-sm font-semibold transition-colors disabled:opacity-40 flex items-center gap-2">
              {liveGlobalSaving ? <><span className="animate-spin inline-block w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full" /> Saving...</> : 'Save Settings'}
            </button>
          </div>
        </div>
      )}

      {/* Parameters */}
      {activeTab === 'parameters' && (
        <div className="glass-panel p-6">
          <h3 className="text-lg font-bold text-text-primary mb-1">Flag Categories</h3>
          <p className="text-text-secondary text-sm mb-5">Enable or disable specific compliance checks and set their default severity level.</p>
          <div className="space-y-2">
            {params.map(p => (
              <div key={p.category} className={`flex items-center justify-between p-4 rounded-xl transition-colors ${p.is_enabled ? 'bg-white/5' : 'bg-white/2 opacity-60'}`}>
                <div className="flex items-center gap-3 flex-1 min-w-0">
                  <Toggle enabled={p.is_enabled} onChange={v => updateParam(p.category, 'is_enabled', v)} />
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-text-primary">{p.display_name}</p>
                    <p className="text-xs text-text-secondary truncate">{p.description}</p>
                  </div>
                </div>
                <select value={p.default_severity} onChange={e => updateParam(p.category, 'default_severity', e.target.value)}
                  className="ml-4 px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-text-primary text-xs font-semibold focus:outline-none focus:border-brand/50 cursor-pointer">
                  {severityOptions.map(s => <option key={s} value={s} className="bg-gray-900">{s.charAt(0).toUpperCase() + s.slice(1)}</option>)}
                </select>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Prompt */}
      {activeTab === 'prompt' && (
        <div className="glass-panel p-6">
          <h3 className="text-lg font-bold text-text-primary mb-1">QA Analysis Prompt</h3>
          <p className="text-text-secondary text-sm mb-4">Customise the prompt sent to GPT-4o for each ticket's compliance analysis.</p>
          <textarea value={prompt} onChange={e => setPrompt(e.target.value)} rows={18}
            className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-text-primary text-sm font-mono leading-relaxed resize-y focus:outline-none focus:border-brand/50 placeholder:text-text-secondary/30"
            placeholder="Enter your AI analysis prompt..." />
          <div className="flex items-center justify-between mt-4">
            <div>{prompt !== originalPrompt && <span className="text-amber-400 text-xs font-semibold">● Unsaved changes</span>}</div>
            <div className="flex items-center gap-3">
              <button onClick={() => setPrompt(originalPrompt)} disabled={prompt === originalPrompt}
                className="px-4 py-2 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors disabled:opacity-30">Discard</button>
              <button onClick={savePrompt} disabled={promptSaving || prompt === originalPrompt}
                className="px-5 py-2 rounded-lg bg-brand/90 hover:bg-brand text-white text-sm font-semibold transition-colors disabled:opacity-40 flex items-center gap-2">
                {promptSaving ? <><span className="animate-spin inline-block w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full" /> Saving...</> : 'Save Prompt'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════════════════
// Section: Service Call QA Settings
// ══════════════════════════════════════════════════════════════════════════════

function ServiceCallQASection() {
  const [parameters, setParameters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  useEffect(() => {
    qaClient.get('/parameters/service-call')
      .then(res => setParameters(res.data.parameters.map(p => ({
        s_no: p.s_no, parameter_code: p.parameter_code || '',
        parameter_name: p.parameter_name, score: p.score,
        description: p.description || '', auto_fail: p.auto_fail || false,
      }))))
      .catch(() => setError('Failed to load service call parameters.'))
      .finally(() => setLoading(false));
  }, []);

  const total = parameters.reduce((sum, p) => sum + (p.score || 0), 0);

  const handleChange = (s_no, field, value) => {
    setParameters(prev => prev.map(p => p.s_no === s_no ? { ...p, [field]: field === 'score' ? Number(value) : value } : p));
    setSuccessMsg(null); setError(null);
  };

  const handleSubmit = async () => {
    if (total !== 100) { setError(`Scores must sum to 100. Current: ${total}`); return; }
    setSaving(true); setError(null); setSuccessMsg(null);
    try {
      await qaClient.put('/parameters/service-call', { parameters });
      setSuccessMsg('Parameters saved.');
    } catch (err) { setError(err?.response?.data?.detail || 'Failed to save.'); }
    finally { setSaving(false); }
  };

  if (loading) {
    return <div className="flex items-center justify-center h-40"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand" /></div>;
  }

  return (
    <div>
      <div className={`glass-panel p-4 mb-6 flex items-center justify-between ${total !== 100 ? 'border border-red-500/40' : 'border border-green-500/20'}`}>
        <span className="text-sm text-text-secondary">Total score</span>
        <span className={`text-2xl font-black ${total === 100 ? 'text-green-400' : 'text-red-400'}`}>{total} / 100</span>
      </div>
      <div className="space-y-3 mb-6">
        {parameters.map(p => (
          <div key={p.s_no} className="glass-panel p-4">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs font-bold text-brand bg-brand/10 px-2 py-0.5 rounded">#{p.s_no}</span>
              {p.parameter_code && <span className="text-xs text-text-secondary bg-white/5 px-2 py-0.5 rounded">{p.parameter_code}</span>}
              {p.auto_fail && <span className="text-xs font-semibold text-red-400 bg-red-500/10 px-2 py-0.5 rounded">Auto-Fail</span>}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="sm:col-span-2">
                <label className="block text-xs text-text-secondary mb-1">Name</label>
                <input type="text" value={p.parameter_name} onChange={e => handleChange(p.s_no, 'parameter_name', e.target.value)}
                  className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50" />
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1">Score</label>
                <input type="number" min={0} max={100} value={p.score} onChange={e => handleChange(p.s_no, 'score', e.target.value)}
                  className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50" />
              </div>
            </div>
            <div className="mt-2">
              <label className="block text-xs text-text-secondary mb-1">Description</label>
              <textarea rows={2} value={p.description} onChange={e => handleChange(p.s_no, 'description', e.target.value)}
                className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 resize-none" />
            </div>
          </div>
        ))}
      </div>
      {error && <div className="mb-4 px-4 py-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{error}</div>}
      {successMsg && <div className="mb-4 px-4 py-3 rounded-lg bg-green-500/10 border border-green-500/30 text-green-400 text-sm">{successMsg}</div>}
      <div className="flex justify-end">
        <button onClick={handleSubmit} disabled={saving || total !== 100}
          className="px-6 py-2.5 rounded-lg bg-brand text-white text-sm font-semibold hover:opacity-90 transition-opacity disabled:opacity-40">
          {saving ? 'Saving…' : 'Save Parameters'}
        </button>
      </div>
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════════════════
// Main Settings Page — three sections with top-level tabs
// ══════════════════════════════════════════════════════════════════════════════

const SECTIONS = [
  { key: 'ticket-qa',       label: 'Ticket QA',        dot: 'bg-brand',     icon: '🎫' },
  { key: 'live-qa',         label: 'Live QA',          dot: 'bg-red-400',   icon: '🔴' },
  { key: 'service-call-qa', label: 'Service Call QA',  dot: 'bg-green-400', icon: '📞' },
];

export default function QASettingsPage() {
  const navigate = useNavigate();
  const [activeSection, setActiveSection] = useState('ticket-qa');

  return (
    <div className="p-8 pb-20 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex items-center gap-4 mb-8">
        <button onClick={() => navigate(-1)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors border border-white/10">
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="15 18 9 12 15 6" /></svg>
          Back
        </button>
        <div>
          <h1 className="text-2xl font-black text-text-primary flex items-center gap-2">
            <svg className="w-6 h-6 text-text-secondary" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 01-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z" /></svg>
            QA Settings
          </h1>
          <p className="text-text-secondary text-sm mt-0.5">Configure parameters, prompts, and thresholds for all QA modules</p>
        </div>
      </div>

      {/* Section tabs */}
      <div className="flex gap-2 mb-8">
        {SECTIONS.map(s => (
          <button key={s.key} onClick={() => setActiveSection(s.key)}
            className={`flex items-center gap-2 px-5 py-3 rounded-xl text-sm font-bold transition-all border ${
              activeSection === s.key
                ? 'bg-white/10 text-text-primary border-white/20 shadow-lg'
                : 'bg-white/3 text-text-secondary hover:text-text-primary border-white/5 hover:border-white/10'
            }`}>
            <span className={`inline-block w-2.5 h-2.5 rounded-full ${s.dot}`} />
            {s.label}
          </button>
        ))}
      </div>

      {/* Section content */}
      {activeSection === 'ticket-qa' && <TicketQASection />}
      {activeSection === 'live-qa' && <LiveQASection />}
      {activeSection === 'service-call-qa' && <ServiceCallQASection />}
    </div>
  );
}
