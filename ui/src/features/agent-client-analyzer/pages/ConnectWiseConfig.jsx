import { useState } from 'react';
import { Database, ArrowLeft, Save } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function ConnectWiseConfig() {
  const navigate = useNavigate();
  const [isSaving, setIsSaving] = useState(false);
  
  const [form, setForm] = useState({
    api_member_identifier: '',
    company_id: '',
    hostname: '',
    private_api_key: '',
    public_api_key: '',
    api_member_id: '',
    client_id: ''
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      await analyzerClient.post('/api/proxy/data-sources', {
        integration_name: 'connectwise',
        auth_type: 'api_key',
        metadata: {
          company_id: form.company_id,
          hostname: form.hostname
        },
        secrets: {
          api_member_identifier: form.api_member_identifier,
          private_api_key: form.private_api_key,
          public_api_key: form.public_api_key,
          api_member_id: form.api_member_id,
          client_id: form.client_id
        }
      });
      alert('ConnectWise successfully connected!');
      navigate('/agents/agent-client-analyzer');
    } catch (err) {
      console.error("Failed to save ConnectWise config:", err);
      alert("Failed to save integration. Check console.");
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="p-8 pb-20 max-w-4xl mx-auto">
      {/* Header */}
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
              Configure ConnectWise
            </h1>
            <p className="text-text-secondary mt-1">Connect your ConnectWise Manage instance using API Member credentials.</p>
          </div>
        </div>
      </div>

      <div className="glass-panel p-8">
        <h2 className="text-xl font-semibold text-text-primary mb-8 border-b border-glass-border pb-4">Parameters</h2>
        
        <form onSubmit={handleSubmit} className="flex flex-col gap-8">
          
          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-start">
            <div className="md:col-span-4 flex flex-col gap-1 pt-2">
              <label className="text-sm font-semibold text-text-primary">
                API Member Identifier <span className="text-red-400">*</span>
              </label>
              <span className="text-xs text-text-muted leading-snug">
                This is the Identifier of the Member that we'll use to authenticate with the CW API.
              </span>
            </div>
            <div className="md:col-span-8">
              <input 
                type="text"
                required
                placeholder="Rewst"
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand font-medium"
                value={form.api_member_identifier}
                onChange={(e) => setForm({...form, api_member_identifier: e.target.value})}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
            <div className="md:col-span-4 flex flex-col gap-1">
              <label className="text-sm font-semibold text-text-primary">
                Company ID <span className="text-red-400">*</span>
              </label>
            </div>
            <div className="md:col-span-8">
              <input 
                type="text"
                required
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand"
                value={form.company_id}
                onChange={(e) => setForm({...form, company_id: e.target.value})}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-start">
            <div className="md:col-span-4 flex flex-col gap-1 pt-2">
              <label className="text-sm font-semibold text-text-primary">
                Hostname <span className="text-red-400">*</span>
              </label>
              <span className="text-xs text-text-muted leading-snug">
                CW Manage hostname, e.g. 'na.myconnectwise.net'
              </span>
            </div>
            <div className="md:col-span-8">
              <input 
                type="text"
                required
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand"
                value={form.hostname}
                onChange={(e) => setForm({...form, hostname: e.target.value})}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
            <div className="md:col-span-4 flex flex-col gap-1">
              <label className="text-sm font-semibold text-text-primary">
                Private API Key <span className="text-red-400">*</span>
              </label>
            </div>
            <div className="md:col-span-8">
              <input 
                type="password"
                required
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand font-mono"
                value={form.private_api_key}
                onChange={(e) => setForm({...form, private_api_key: e.target.value})}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
            <div className="md:col-span-4 flex flex-col gap-1">
              <label className="text-sm font-semibold text-text-primary">
                Public API Key <span className="text-red-400">*</span>
              </label>
            </div>
            <div className="md:col-span-8">
              <input 
                type="text"
                required
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand font-mono"
                value={form.public_api_key}
                onChange={(e) => setForm({...form, public_api_key: e.target.value})}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-start">
            <div className="md:col-span-4 flex flex-col gap-1 pt-2">
              <label className="text-sm font-semibold text-text-primary">
                API Member ID
              </label>
              <span className="text-xs text-text-muted leading-snug">
                This is the numerical ID of the Member as retrieved from CW API endpoint /system/members
              </span>
            </div>
            <div className="md:col-span-8">
              <input 
                type="text"
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand"
                value={form.api_member_id}
                onChange={(e) => setForm({...form, api_member_id: e.target.value})}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-start">
            <div className="md:col-span-4 flex flex-col gap-1 pt-2">
              <label className="text-sm font-semibold text-text-primary">
                Client ID
              </label>
              <span className="text-xs text-text-muted leading-snug">
                The Client ID for the API, by default Rewst's client ID will be used.
              </span>
            </div>
            <div className="md:col-span-8">
              <input 
                type="text"
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand"
                value={form.client_id}
                onChange={(e) => setForm({...form, client_id: e.target.value})}
              />
            </div>
          </div>

          <div className="pt-8 border-t border-glass-border flex justify-end gap-3 mt-4">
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
              {isSaving ? 'Connecting...' : 'Connect ConnectWise'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
