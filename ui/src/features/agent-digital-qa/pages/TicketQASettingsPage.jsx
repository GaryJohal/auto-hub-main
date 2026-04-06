import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

export default function TicketQASettingsPage() {
  const navigate = useNavigate();
  const [upsellPrompt, setUpsellPrompt] = useState('');
  const [originalUpsellPrompt, setOriginalUpsellPrompt] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState(null);

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  useEffect(() => {
    qaClient.get('/ticket-qa/config/upsell-prompt')
      .then(res => {
        setUpsellPrompt(res.data.prompt_template);
        setOriginalUpsellPrompt(res.data.prompt_template);
      })
      .catch(err => console.error('Failed to load upsell prompt:', err))
      .finally(() => setLoading(false));
  }, []);

  const savePrompt = async () => {
    setSaving(true);
    try {
      const res = await qaClient.put('/ticket-qa/config/upsell-prompt', { prompt_template: upsellPrompt });
      setOriginalUpsellPrompt(res.data.prompt_template);
      showToast('Upsell prompt saved');
    } catch (err) {
      showToast(err?.response?.data?.detail || 'Failed to save upsell prompt', 'error');
    } finally { setSaving(false); }
  };

  return (
    <div className="p-8 pb-20 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div className="flex items-center gap-4">
          <button onClick={() => navigate('/agents/agent-digital-qa/ticket-qa')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors border border-white/10">
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="15 18 9 12 15 6" /></svg>
            Back
          </button>
          <div>
            <h1 className="text-2xl font-black text-text-primary">Ticket QA Settings</h1>
            <p className="text-text-secondary text-sm mt-0.5">Configure upsell opportunity detection for closed-ticket audits</p>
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
        <div className="glass-panel p-6">
          <div className="flex items-start gap-3 mb-4">
            <div className="w-10 h-10 rounded-xl bg-emerald-500/20 flex items-center justify-center shrink-0">
              <svg className="w-5 h-5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M2.25 18L9 11.25l4.306 4.307a11.95 11.95 0 015.814-5.519l2.74-1.22m0 0l-5.94-2.28m5.94 2.28l-2.28 5.941" />
              </svg>
            </div>
            <div>
              <h3 className="text-lg font-bold text-text-primary">Upsell Opportunity Prompt</h3>
              <p className="text-text-secondary text-sm mt-0.5">
                This prompt is used by GPT-4o to identify MSP upsell and cross-sell opportunities in each closed ticket audit.
                Stakeholders can edit this to tune what types of revenue opportunities are detected.
              </p>
            </div>
          </div>

          <div className="mb-4 p-3 rounded-xl bg-emerald-500/5 border border-emerald-500/20">
            <p className="text-xs text-emerald-400 font-semibold mb-1">🔑 MSP Revenue Categories Detected:</p>
            <div className="flex flex-wrap gap-2 mt-2">
              {['License Expiry', 'Warranty / Lifecycle', 'Service Gaps', 'Cloud Opportunities', 'Plan Upgrades', 'Security & Compliance', 'Business Continuity'].map(cat => (
                <span key={cat} className="text-[10px] font-semibold px-2 py-1 rounded-lg bg-emerald-500/10 text-emerald-400/80 border border-emerald-500/20">{cat}</span>
              ))}
            </div>
          </div>

          <textarea
            value={upsellPrompt}
            onChange={e => setUpsellPrompt(e.target.value)}
            rows={26}
            className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-text-primary text-sm font-mono leading-relaxed resize-y focus:outline-none focus:border-emerald-500/50 placeholder:text-text-secondary/30"
            placeholder="Enter your upsell opportunity detection prompt..."
          />

          <div className="flex items-center justify-between mt-4">
            <div className="flex items-center gap-2">
              {upsellPrompt !== originalUpsellPrompt && (
                <span className="text-amber-400 text-xs font-semibold">● Unsaved changes</span>
              )}
            </div>
            <div className="flex items-center gap-3">
              <button onClick={() => setUpsellPrompt(originalUpsellPrompt)} disabled={upsellPrompt === originalUpsellPrompt}
                className="px-4 py-2 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors disabled:opacity-30">
                Discard
              </button>
              <button onClick={savePrompt} disabled={saving || upsellPrompt === originalUpsellPrompt}
                className="px-5 py-2 rounded-lg bg-emerald-600/90 hover:bg-emerald-600 text-white text-sm font-semibold transition-colors disabled:opacity-40 flex items-center gap-2">
                {saving ? <><span className="animate-spin inline-block w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full" /> Saving...</> : 'Save Upsell Prompt'}
              </button>
            </div>
          </div>

          {/* Help */}
          <div className="mt-6 p-4 rounded-xl bg-white/3 border border-white/5">
            <h4 className="text-xs font-bold text-text-primary mb-2">Upsell Prompt Tips</h4>
            <ul className="text-xs text-text-secondary space-y-1.5">
              <li>• Use <code className="text-emerald-400">{'{ticket_json}'}</code> exactly once — it will be replaced with ticket data</li>
              <li>• The AI must return a JSON object with <code className="text-emerald-400">upsell_opportunities</code>, <code className="text-emerald-400">has_opportunities</code>, and <code className="text-emerald-400">summary</code></li>
              <li>• Each opportunity should have: <code className="text-emerald-400">type</code>, <code className="text-emerald-400">title</code>, <code className="text-emerald-400">detail</code>, <code className="text-emerald-400">confidence</code>, <code className="text-emerald-400">estimated_value</code>, <code className="text-emerald-400">urgency</code>, <code className="text-emerald-400">evidence</code></li>
              <li>• Types: <code className="text-emerald-400">license_expiry</code>, <code className="text-emerald-400">warranty_lifecycle</code>, <code className="text-emerald-400">service_gap</code>, <code className="text-emerald-400">cloud_opportunity</code>, <code className="text-emerald-400">plan_upgrade</code>, <code className="text-emerald-400">security_compliance</code>, <code className="text-emerald-400">business_continuity</code></li>
              <li>• Confidence: <code className="text-green-400">high</code> / <code className="text-amber-400">medium</code> / <code className="text-gray-400">low</code></li>
              <li>• Value: <code className="text-purple-400">premium</code> / <code className="text-emerald-400">high</code> / <code className="text-sky-400">medium</code> / <code className="text-gray-400">low</code></li>
              <li>• Urgency: <code className="text-red-400">immediate</code> / <code className="text-amber-400">short_term</code> / <code className="text-sky-400">long_term</code></li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
