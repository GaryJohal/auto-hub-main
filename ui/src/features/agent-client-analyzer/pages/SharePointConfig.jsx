import { useState } from 'react';
import { Database, ArrowLeft, Save } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function SharePointConfig() {
  const navigate = useNavigate();
  const [isSaving, setIsSaving] = useState(false);
  
  const [form, setForm] = useState({
    tenant_id: '',
    client_id: '',
    client_secret: '',
    site_url: ''
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      await analyzerClient.post('/api/proxy/data-sources', {
        integration_name: 'sharepoint',
        auth_type: 'oauth2',
        metadata: {
          tenant_id: form.tenant_id,
          site_url: form.site_url
        },
        secrets: {
          client_id: form.client_id,
          client_secret: form.client_secret
        }
      });
      alert('SharePoint successfully connected!');
      navigate('/agents/agent-client-analyzer');
    } catch (err) {
      console.error("Failed to save SharePoint config:", err);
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
              Configure SharePoint
            </h1>
            <p className="text-text-secondary mt-1">Connect your Microsoft 365 SharePoint instance.</p>
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-6">
        
        {/* Help Instructions Block */}
        <div className="glass-panel p-6 border-l-4 border-l-brand/80">
          <h2 className="text-lg font-semibold text-text-primary flex items-center gap-2 mb-4">
            <Database size={18} className="text-brand" />
            Help Instructions
          </h2>
          <div className="text-sm text-text-secondary space-y-3 pl-1">
            <p>To connect SharePoint, you must register an application in your Microsoft Entra ID (Azure AD) portal:</p>
            <ol className="list-decimal list-inside space-y-2 ml-2">
              <li>Log in to the <strong>Microsoft Entra admin center</strong> as an Administrator.</li>
              <li>Navigate to <strong>Identity &gt; Applications &gt; App registrations</strong> and click <strong>New registration</strong>.</li>
              <li>Enter a name (e.g., Automation Hub), and select the appropriate supported account type.</li>
              <li>Copy the <strong>Application (client) ID</strong> and the <strong>Directory (tenant) ID</strong> from the overview page into the form below.</li>
              <li>Navigate to <strong>Certificates &amp; secrets</strong>, generate a <strong>New client secret</strong>, and copy its value.</li>
              <li>Under <strong>API permissions</strong>, grant <code>Sites.ReadWrite.All</code> (or similar appropriate SharePoint permissions) and ensure you click <strong>Grant admin consent</strong>.</li>
            </ol>
          </div>
        </div>

        <div className="glass-panel p-8">
          <h2 className="text-lg font-semibold text-text-primary mb-6">Configuration Parameters</h2>
          <form onSubmit={handleSubmit} className="flex flex-col gap-8">
            
            <div className="flex flex-col gap-2">
              <label className="text-sm font-semibold text-text-primary">
                Tenant ID (Directory ID) <span className="text-red-400">*</span>
              </label>
              <div className="text-xs text-text-muted mb-1">
                The unique identifier of the user's Microsoft 365 organization.
              </div>
              <input 
                type="text"
                required
                placeholder="e.g. 12345678-abcd-1234-abcd-1234567890ab"
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand font-mono text-sm"
                value={form.tenant_id}
                onChange={(e) => setForm({...form, tenant_id: e.target.value})}
              />
            </div>

            <div className="flex flex-col gap-2">
              <label className="text-sm font-semibold text-text-primary">
                Client ID (Application ID) <span className="text-red-400">*</span>
              </label>
              <div className="text-xs text-text-muted mb-1">
                The ID for the application registered in Microsoft Entra ID.
              </div>
              <input 
                type="text"
                required
                placeholder="e.g. 87654321-abcd-4321-abcd-0987654321ba"
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand font-mono text-sm"
                value={form.client_id}
                onChange={(e) => setForm({...form, client_id: e.target.value})}
              />
            </div>

            <div className="flex flex-col gap-2">
              <label className="text-sm font-semibold text-text-primary">
                Client Secret <span className="text-red-400">*</span>
              </label>
              <div className="text-xs text-text-muted mb-1">
                The authentication secret generated for the application. Note: Ensure this field is masked for security.
              </div>
              <input 
                type="password"
                required
                placeholder="Enter Secret Value"
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand font-mono text-sm"
                value={form.client_secret}
                onChange={(e) => setForm({...form, client_secret: e.target.value})}
              />
            </div>

            <div className="flex flex-col gap-2 border-t border-glass-border pt-6 mt-2">
              <label className="text-sm font-semibold text-text-primary">
                SharePoint Site URL <span className="text-red-400">*</span>
              </label>
              <div className="text-xs text-text-muted mb-1">
                The specific site or root URL your tool will be interacting with.
              </div>
              <input 
                type="url"
                required
                placeholder="https://yourcompany.sharepoint.com/sites/SiteName"
                className="w-full bg-background border border-glass-border text-text-primary rounded-md px-4 py-3 outline-none focus:border-brand text-sm"
                value={form.site_url}
                onChange={(e) => setForm({...form, site_url: e.target.value})}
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
                {isSaving ? 'Connecting...' : 'Connect SharePoint'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
