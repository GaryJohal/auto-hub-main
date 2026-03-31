import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

// ── Ticket QA tab ────────────────────────────────────────────────────────────

function TicketParameters() {
  const [parameters, setParameters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  useEffect(() => {
    qaClient.get('/parameters')
      .then(res => {
        setParameters(res.data.parameters.map(p => ({
          id: p.id,
          name: p.name,
          max_score: p.max_score,
          description: p.description || p.weight_rationale || '',
        })));
      })
      .catch(() => setError('Failed to load parameters.'))
      .finally(() => setLoading(false));
  }, []);

  const handleChange = (id, field, value) => {
    setParameters(prev =>
      prev.map(p => p.id === id ? { ...p, [field]: field === 'max_score' ? Number(value) : value } : p)
    );
    setSuccessMsg(null);
    setError(null);
  };

  const total = parameters.reduce((sum, p) => sum + (p.max_score || 0), 0);

  const handleSubmit = async () => {
    if (total !== 100) {
      setError(`Scores must sum to 100. Current total: ${total}`);
      return;
    }
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await qaClient.put('/parameters', { parameters: parameters.map(p => ({ ...p, weight_rationale: p.description })) });
      setSuccessMsg('Parameters saved successfully.');
    } catch (err) {
      const detail = err?.response?.data?.detail;
      setError(detail || 'Failed to save parameters.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
      </div>
    );
  }

  return (
    <>
      <div className={`glass-panel p-4 mb-6 flex items-center justify-between ${total !== 100 ? 'border border-red-500/40' : 'border border-green-500/20'}`}>
        <span className="text-sm text-text-secondary">Total max score</span>
        <span className={`text-2xl font-black ${total === 100 ? 'text-green-400' : 'text-red-400'}`}>
          {total} / 100
        </span>
      </div>

      <div className="space-y-4 mb-6">
        {parameters.map(p => (
          <div key={p.id} className="glass-panel p-5">
            <div className="flex items-center gap-2 mb-3">
              <span className="text-xs font-bold text-brand bg-brand/10 px-2 py-0.5 rounded">{p.id}</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="sm:col-span-2">
                <label className="block text-xs text-text-secondary mb-1">Parameter Name</label>
                <input
                  type="text"
                  value={p.name}
                  onChange={e => handleChange(p.id, 'name', e.target.value)}
                  className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 transition-colors"
                />
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1">Max Score</label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  value={p.max_score}
                  onChange={e => handleChange(p.id, 'max_score', e.target.value)}
                  className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 transition-colors"
                />
              </div>
            </div>
            <div className="mt-3">
              <label className="block text-xs text-text-secondary mb-1">Description</label>
              <textarea
                rows={2}
                value={p.description}
                onChange={e => handleChange(p.id, 'description', e.target.value)}
                className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 transition-colors resize-none"
              />
            </div>
          </div>
        ))}
      </div>

      {error && (
        <div className="mb-4 px-4 py-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{error}</div>
      )}
      {successMsg && (
        <div className="mb-4 px-4 py-3 rounded-lg bg-green-500/10 border border-green-500/30 text-green-400 text-sm">{successMsg}</div>
      )}

      <div className="flex justify-end">
        <button
          onClick={handleSubmit}
          disabled={saving || total !== 100}
          className="px-6 py-2.5 rounded-lg bg-brand text-white text-sm font-semibold hover:opacity-90 transition-opacity disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {saving ? 'Saving…' : 'Save Parameters'}
        </button>
      </div>
    </>
  );
}

// ── Service Call QA tab ──────────────────────────────────────────────────────

function ServiceCallParameters() {
  const [parameters, setParameters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  useEffect(() => {
    qaClient.get('/parameters/service-call')
      .then(res => {
        setParameters(res.data.parameters.map(p => ({
          s_no: p.s_no,
          parameter_code: p.parameter_code || '',
          parameter_name: p.parameter_name,
          score: p.score,
          description: p.description || '',
          auto_fail: p.auto_fail || false,
        })));
      })
      .catch(() => setError('Failed to load service call parameters.'))
      .finally(() => setLoading(false));
  }, []);

  const handleChange = (s_no, field, value) => {
    setParameters(prev =>
      prev.map(p => p.s_no === s_no ? { ...p, [field]: field === 'score' ? Number(value) : value } : p)
    );
    setSuccessMsg(null);
    setError(null);
  };

  const total = parameters.reduce((sum, p) => sum + (p.score || 0), 0);

  const handleSubmit = async () => {
    if (total !== 100) {
      setError(`Scores must sum to 100. Current total: ${total}`);
      return;
    }
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await qaClient.put('/parameters/service-call', { parameters });
      setSuccessMsg('Parameters saved successfully.');
    } catch (err) {
      const detail = err?.response?.data?.detail;
      setError(detail || 'Failed to save parameters.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-brand" />
      </div>
    );
  }

  return (
    <>
      <div className={`glass-panel p-4 mb-6 flex items-center justify-between ${total !== 100 ? 'border border-red-500/40' : 'border border-green-500/20'}`}>
        <span className="text-sm text-text-secondary">Total score</span>
        <span className={`text-2xl font-black ${total === 100 ? 'text-green-400' : 'text-red-400'}`}>
          {total} / 100
        </span>
      </div>

      <div className="space-y-4 mb-6">
        {parameters.map(p => (
          <div key={p.s_no} className="glass-panel p-5">
            <div className="flex items-center gap-2 mb-3">
              <span className="text-xs font-bold text-brand bg-brand/10 px-2 py-0.5 rounded">#{p.s_no}</span>
              {p.parameter_code && (
                <span className="text-xs text-text-secondary bg-white/5 px-2 py-0.5 rounded">{p.parameter_code}</span>
              )}
              {p.auto_fail && (
                <span className="text-xs font-semibold text-red-400 bg-red-500/10 px-2 py-0.5 rounded">Auto-Fail</span>
              )}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="sm:col-span-2">
                <label className="block text-xs text-text-secondary mb-1">Parameter Name</label>
                <input
                  type="text"
                  value={p.parameter_name}
                  onChange={e => handleChange(p.s_no, 'parameter_name', e.target.value)}
                  className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 transition-colors"
                />
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1">Score</label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  value={p.score}
                  onChange={e => handleChange(p.s_no, 'score', e.target.value)}
                  className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 transition-colors"
                />
              </div>
            </div>
            <div className="mt-3">
              <label className="block text-xs text-text-secondary mb-1">Description</label>
              <textarea
                rows={2}
                value={p.description}
                onChange={e => handleChange(p.s_no, 'description', e.target.value)}
                className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-brand/50 transition-colors resize-none"
              />
            </div>
          </div>
        ))}
      </div>

      {error && (
        <div className="mb-4 px-4 py-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{error}</div>
      )}
      {successMsg && (
        <div className="mb-4 px-4 py-3 rounded-lg bg-green-500/10 border border-green-500/30 text-green-400 text-sm">{successMsg}</div>
      )}

      <div className="flex justify-end">
        <button
          onClick={handleSubmit}
          disabled={saving || total !== 100}
          className="px-6 py-2.5 rounded-lg bg-brand text-white text-sm font-semibold hover:opacity-90 transition-opacity disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {saving ? 'Saving…' : 'Save Parameters'}
        </button>
      </div>
    </>
  );
}

// ── Main page with tabs ──────────────────────────────────────────────────────

const TABS = [
  { id: 'ticket', label: 'Ticket QA' },
  { id: 'service-call', label: 'Service Call QA' },
];

export default function ParametersPage() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('ticket');

  return (
    <div className="p-8 pb-20 max-w-4xl mx-auto">

      {/* Header */}
      <div className="flex items-center gap-4 mb-8">
        <button
          onClick={() => navigate('/agents/agent-digital-qa')}
          className="text-text-secondary hover:text-text-primary transition-colors text-sm"
        >
          ← Back
        </button>
        <div>
          <h1 className="text-3xl font-black tracking-tight text-text-primary">Audit Parameters</h1>
          <p className="text-text-secondary mt-0.5 text-sm">Edit quality scoring weights and descriptions</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 mb-6 glass-panel p-1 w-fit rounded-xl">
        {TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-5 py-2 rounded-lg text-sm font-semibold transition-colors ${
              activeTab === tab.id
                ? 'bg-brand text-white'
                : 'text-text-secondary hover:text-text-primary'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {activeTab === 'ticket' ? <TicketParameters /> : <ServiceCallParameters />}
    </div>
  );
}
