import { useState } from 'react';
import { Database, ArrowLeft, Save } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function HaloPSAConfig() {
  const navigate = useNavigate();
  const [isSaving, setIsSaving] = useState(false);
  
  const [form, setForm] = useState({
    client_id: '',
    client_secret: '',
    resource_server_hostname: '',
    auth_server_hostname: '',
    is_on_premise: false,
    tenant_id: ''
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      // Send the explicit mapping for Halo PSA
      await analyzerClient.post('/api/proxy/data-sources', {
        integration_name: 'halo-psa',
        auth_type: 'oauth2',
        metadata: {
          resource_server_hostname: form.resource_server_hostname,
          auth_server_hostname: form.auth_server_hostname || form.resource_server_hostname,
          is_on_premise: form.is_on_premise,
          tenant_id: form.tenant_id
        },
        secrets: {
          client_id: form.client_id,
          client_secret: form.client_secret
        }
      });
      alert('Halo PSA successfully connected!');
      navigate('/agents/agent-client-analyzer'); // Back to hub
    } catch (err) {
      console.error("Failed to save Halo PSA config:", err);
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
              Configure Halo PSA
            </h1>
            <p className="text-text-secondary mt-1">Connect your Halo PSA instance using OAuth2 application credentials.</p>
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-6">
        
        {/* Setup Instructions Block */}
        <div className="glass-panel p-6 border-l-4 border-l-brand/80">
          <h2 className="text-lg font-semibold text-text-primary flex items-center gap-2 mb-4">
            <Database size={18} className="text-brand" />
            Setup Instructions
          </h2>
          <div className="text-sm text-text-secondary space-y-3 pl-1">
            <p>While logged in to HaloPSA as an administrator:</p>
            <ol className="list-decimal list-inside space-y-2 ml-2">
              <li>Create an Agent for the system to use (e.g., <strong>Automation Hub API</strong>). Navigate to <strong>Configuration &gt; Agents &gt; New</strong>. Grant permissions accordingly.</li>
              <li>Create an Application. Navigate to <strong>Configuration &gt; Integrations &gt; HaloPSA API</strong>.</li>
              <li>Select <strong>View Applications</strong>, then click <strong>New</strong>.</li>
              <li>Use the authentication method <strong>Client ID and Secret (Services)</strong>.</li>
              <li>Navigate to the permissions tab and select the <strong>all</strong> option.</li>
              <li>Enter the returned Client ID and Secret into the form below.</li>
            </ol>
            <div className="mt-4 p-3 bg-brand/5 border border-brand/20 rounded-md text-brand">
              <strong>NOTE:</strong> On-premise instances may require allowing our outbound IP address (e.g., <code>3.139.170.31</code>) through firewall whitelists.
            </div>
          </div>
        </div>

        <div className="glass-panel p-8">
          <h2 className="text-lg font-semibold text-text-primary mb-6">Configuration Parameters</h2>
          <form onSubmit={handleSubmit} className="flex flex-col gap-6">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              
              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">
                  Client ID <span className="text-red-400">*</span>
                </label>
                <div className="text-xs text-text-muted mb-1">ID for the Application registered in HaloPSA</div>
                <input 
                  type="text"
                  required
                  placeholder="e.g. 12345678-abcd-...."
                  className="bg-background border border-glass-border text-text-primary rounded-md px-4 py-2 outline-none focus:border-brand font-mono text-sm"
                  value={form.client_id}
                  onChange={(e) => setForm({...form, client_id: e.target.value})}
                />
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">
                  Client Secret <span className="text-red-400">*</span>
                </label>
                <div className="text-xs text-text-muted mb-1">Authentication secret for the Application</div>
                <input 
                  type="password"
                  required
                  placeholder="Enter Secret"
                  className="bg-background border border-glass-border text-text-primary rounded-md px-4 py-2 outline-none focus:border-brand font-mono text-sm"
                  value={form.client_secret}
                  onChange={(e) => setForm({...form, client_secret: e.target.value})}
                />
              </div>

              <div className="flex flex-col gap-2 md:col-span-2 border-t border-glass-border pt-4 mt-2">
                <label className="text-sm font-medium text-text-secondary">
                  Resource Server Hostname <span className="text-red-400">*</span>
                </label>
                <div className="text-xs text-text-muted mb-1">HaloPSA Resource Server hostname, e.g. 'example.halopsa.com'</div>
                <input 
                  type="text"
                  required
                  placeholder="example.halopsa.com"
                  className="bg-background border border-glass-border text-text-primary rounded-md px-4 py-2 outline-none focus:border-brand text-sm"
                  value={form.resource_server_hostname}
                  onChange={(e) => setForm({...form, resource_server_hostname: e.target.value})}
                />
              </div>

              <div className="flex flex-col gap-2 md:col-span-2">
                <label className="text-sm font-medium text-text-secondary">
                  Auth Server Hostname
                </label>
                <div className="text-xs text-text-muted mb-1">HaloPSA Auth Server hostname, if different from Resource Server</div>
                <input 
                  type="text"
                  placeholder="auth.halopsa.com (Optional)"
                  className="bg-background border border-glass-border text-text-primary rounded-md px-4 py-2 outline-none focus:border-brand text-sm"
                  value={form.auth_server_hostname}
                  onChange={(e) => setForm({...form, auth_server_hostname: e.target.value})}
                />
              </div>

              <div className="flex flex-col gap-2 pt-2">
                <label className="text-sm font-medium text-text-secondary flex items-center gap-2 cursor-pointer">
                  <input 
                    type="checkbox"
                    className="w-4 h-4 accent-brand cursor-pointer"
                    checked={form.is_on_premise}
                    onChange={(e) => setForm({...form, is_on_premise: e.target.checked})}
                  />
                  <span>Is On Premise?</span>
                </label>
                <div className="text-xs text-text-muted ml-6">Whether the instance is hosted on an on-premise server</div>
              </div>

              {!form.is_on_premise && (
                <div className="flex flex-col gap-2 animate-in fade-in slide-in-from-top-1">
                  <label className="text-sm font-medium text-text-secondary">
                    Tenant ID <span className="text-red-400">*</span>
                  </label>
                  <div className="text-xs text-text-muted mb-1">Required for cloud hosted instances (Configuration &gt; Integrations &gt; HaloPSA API &gt; API Details)</div>
                  <input 
                    type="text"
                    required={!form.is_on_premise}
                    placeholder="Enter Tenant ID"
                    className="bg-background border border-glass-border text-text-primary rounded-md px-4 py-2 outline-none focus:border-brand font-mono text-sm"
                    value={form.tenant_id}
                    onChange={(e) => setForm({...form, tenant_id: e.target.value})}
                  />
                </div>
              )}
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
                className="btn btn-primary px-6 py-2 flex items-center gap-2 disabled:opacity-50"
              >
                <Save size={18} />
                {isSaving ? 'Connecting...' : 'Connect Halo PSA'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
