import { useState } from 'react';
import { Database, ArrowLeft, Save } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function NableConfig() {
  const navigate = useNavigate();
  const [isSaving, setIsSaving] = useState(false);
  const [form, setForm] = useState({
    server_url: '',
    token: ''
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      await analyzerClient.post('/api/proxy/data-sources', {
        integration_name: 'nable_ncentral',
        auth_type: 'bearer_token',
        metadata: {
          server_url: form.server_url
        },
        secrets: {
          token: form.token
        }
      });
      alert('N-able N-central successfully connected!');
      navigate('/agents/agent-client-analyzer');
    } catch (err) {
      console.error('Failed to save N-able config:', err);
      alert('Failed to save integration. Check console for details.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="p-8 pb-20 max-w-4xl mx-auto">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
        <div className="flex items-center gap-4">
          <button
            onClick={() => navigate(-1)}
            className="w-10 h-10 rounded-lg bg-background-tertiary flex items-center justify-center text-text-secondary hover:text-text-primary hover:bg-white/10 transition-colors"
          >
            <ArrowLeft size={20} />
          </button>
          <div>
            <h1 className="text-3xl font-bold text-text-primary flex items-center gap-3">
              Configure N-able N-central
            </h1>
            <p className="text-text-secondary mt-1">Connect your N-central instance using the JWT/API token generated in the N-central UI.</p>
          </div>
        </div>
      </div>

      <div className="glass-panel p-6 border-l-4 border-l-brand/80">
        <h2 className="text-lg font-semibold text-text-primary flex items-center gap-2 mb-4">
          <Database size={18} className="text-brand" />
          Setup Instructions
        </h2>
        <div className="text-sm text-text-secondary space-y-3 pl-1">
          <p>To connect N-able N-central:</p>
          <ol className="list-decimal list-inside space-y-2 ml-2">
            <li>Open N-central and generate a JWT/API token from the integrations section.</li>
            <li>Enter your N-central server URL and the generated token below.</li>
            <li>We will exchange the token for an access token and refresh token using <code>/api/auth/authenticate</code>.</li>
          </ol>
          <div className="mt-4 p-3 bg-brand/5 border border-brand/20 rounded-md text-brand">
            <strong>NOTE:</strong> Enter the base server URL, for example <code>https://ncod147.n-able.com</code>.
          </div>
        </div>
      </div>

      <div className="glass-panel p-8 mt-6">
        <h2 className="text-lg font-semibold text-text-primary mb-6">Configuration Parameters</h2>
        <form onSubmit={handleSubmit} className="flex flex-col gap-8">
          <div className="flex flex-col gap-2">
            <label className="text-sm font-medium text-text-secondary">
              N-central Server URL <span className="text-red-400">*</span>
            </label>
            <div className="text-xs text-text-muted mb-1">The base N-central hostname, for example <code>https://ncod147.n-able.com</code>.</div>
            <input
              type="url"
              required
              placeholder="https://ncod147.n-able.com"
              className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand text-sm"
              value={form.server_url}
              onChange={(e) => setForm({ ...form, server_url: e.target.value })}
            />
          </div>

          <div className="flex flex-col gap-2">
            <label className="text-sm font-medium text-text-secondary">
              JWT / API Token <span className="text-red-400">*</span>
            </label>
            <div className="text-xs text-text-muted mb-1">The token generated in the N-central UI used to authenticate with the N-able API.</div>
            <input
              type="password"
              required
              placeholder="Enter JWT or API token"
              className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand font-mono text-sm"
              value={form.token}
              onChange={(e) => setForm({ ...form, token: e.target.value })}
            />
          </div>

          <div className="pt-6 border-t border-glass-border flex justify-end gap-3 mt-4">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="btn btn-glass px-6 py-2"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="btn btn-primary px-8 py-2 flex items-center gap-2 disabled:opacity-50 text-base font-semibold shadow-glow"
            >
              <Save size={18} />
              {isSaving ? 'Connecting...' : 'Connect N-able'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
