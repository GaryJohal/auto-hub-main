import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Settings, Plus, Trash2, KeyRound, EyeOff, XCircle } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';

const hubClient = createAgentClient('automation-hub-service');

export default function AgentSettingsPage() {
  const { agentName } = useParams();
  const navigate = useNavigate();
  
  const [agent, setAgent] = useState(null);
  const [configs, setConfigs] = useState([]);
  const [loading, setLoading] = useState(true);
  
  const [showModal, setShowModal] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [newConfig, setNewConfig] = useState({
    config_key: '',
    config_value: '',
    description: '',
    is_secret: false
  });

  // 1. Fetch Agent by name
  useEffect(() => {
    const fetchAgentAndConfigs = async () => {
      try {
        setLoading(true);
        // Find the correct agent from the master list
        const agentsRes = await hubClient.get('/api/hub/agents');
        const foundAgent = agentsRes.data.find(a => a.name === agentName);
        
        if (!foundAgent) {
          throw new Error('Agent not found');
        }
        
        setAgent(foundAgent);

        // Fetch configs using the found ID
        const configsRes = await hubClient.get(`/api/hub/agents/${foundAgent.id}/configs`);
        setConfigs(configsRes.data);
      } catch (err) {
        console.error('Error fetching agent or configs:', err);
        alert('Failed to load agent settings.');
      } finally {
        setLoading(false);
      }
    };

    if (agentName) {
      fetchAgentAndConfigs();
    }
  }, [agentName]);

  const handleAddConfig = async (e) => {
    e.preventDefault();
    if (!newConfig.config_key || !newConfig.config_value) return;
    
    setIsSaving(true);
    try {
      const res = await hubClient.post(`/api/hub/agents/${agent.id}/configs`, newConfig);
      
      // Update state locally
      setConfigs(prev => [...prev, res.data].sort((a,b) => a.config_key.localeCompare(b.config_key)));
      setShowModal(false);
      setNewConfig({ config_key: '', config_value: '', description: '', is_secret: false });
    } catch (err) {
      console.error('Error adding config:', err);
      // Handle explicit 409 conflict vs generic 500
      if (err.response?.status === 409) {
        alert(`Config key '${newConfig.config_key}' already exists for this agent!`);
      } else {
        alert('Failed to save configuration feature.');
      }
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteConfig = async (configId, configKey) => {
    if (!window.confirm(`Are you sure you want to delete the configuration '${configKey}'?`)) return;
    
    try {
      await hubClient.delete(`/api/hub/agents/${agent.id}/configs/${configId}`);
      setConfigs(prev => prev.filter(c => c.id !== configId));
    } catch (err) {
      console.error('Error deleting config:', err);
      alert('Failed to delete configuration.');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-10 h-10 border-4 border-brand border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  if (!agent) {
    return (
      <div className="p-8 text-center text-text-secondary mt-10">
        <h2 className="text-2xl font-bold text-text-primary mb-2">Agent Not Found</h2>
        <p>Could not find an agent with the key '{agentName}'</p>
        <button className="btn btn-primary mt-6 px-6 py-2" onClick={() => navigate('/')}>Return to Dashboard</button>
      </div>
    );
  }

  return (
    <div className="p-8 pb-20 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
        <div className="flex items-center gap-4">
          <button 
            onClick={() => navigate('/')}
            className="w-10 h-10 rounded-lg bg-background-tertiary flex items-center justify-center text-text-secondary hover:text-text-primary hover:bg-white/10 transition-colors"
          >
            <ArrowLeft size={20} />
          </button>
          <div>
            <h1 className="text-3xl font-bold text-text-primary flex items-center gap-3">
              <Settings className="text-brand" /> {agent.display_name} Settings
            </h1>
            <p className="text-text-secondary mt-1">Manage core configuration variables internally available to '{agentName}'</p>
          </div>
        </div>
        <button 
          className="btn btn-primary px-6 py-2.5 shadow-md flex items-center gap-2"
          onClick={() => setShowModal(true)}
        >
          <Plus size={18} /> Add Setting
        </button>
      </div>

      <div className="glass-panel overflow-hidden">
        {configs.length === 0 ? (
          <div className="p-12 text-center text-text-muted flex flex-col items-center">
            <KeyRound size={48} className="mb-4 opacity-30" />
            <h3 className="text-lg font-medium text-text-primary mb-1">No configurations set</h3>
            <p>This agent currently has no defined environment configurations.</p>
          </div>
        ) : (
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-background-tertiary/50 border-b border-glass-border">
                <th className="px-6 py-4 font-semibold text-text-secondary w-1/4">Key</th>
                <th className="px-6 py-4 font-semibold text-text-secondary w-1/3">Value</th>
                <th className="px-6 py-4 font-semibold text-text-secondary w-1/4">Description</th>
                <th className="px-6 py-4 font-semibold text-text-secondary w-24 text-center">Secret</th>
                <th className="px-6 py-4 font-semibold text-text-secondary w-20 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-glass-border">
              {configs.map((config) => (
                <tr key={config.id} className="hover:bg-white/5 transition-colors group">
                  <td className="px-6 py-4">
                    <div className="font-mono text-sm text-brand font-medium">
                      {config.config_key}
                    </div>
                  </td>
                  <td className="px-6 py-4">
                    <div className="font-mono text-sm text-text-primary break-all">
                      {config.config_value}
                    </div>
                  </td>
                  <td className="px-6 py-4 text-sm text-text-secondary">
                    {config.description || <span className="text-text-muted italic">No description</span>}
                  </td>
                  <td className="px-6 py-4 text-center">
                    {config.is_secret ? (
                      <span className="inline-flex items-center justify-center w-6 h-6 rounded bg-brand/10 text-brand mx-auto" title="Encrypted Value">
                        <EyeOff size={14} />
                      </span>
                    ) : (
                      <span className="text-text-muted">-</span>
                    )}
                  </td>
                  <td className="px-6 py-4 text-right">
                    <button 
                      onClick={() => handleDeleteConfig(config.id, config.config_key)}
                      className="p-2 text-text-muted hover:text-red-400 hover:bg-red-400/10 rounded-lg transition-colors"
                      title="Delete Config"
                    >
                      <Trash2 size={16} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Add Config Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
          <div className="glass-panel w-full max-w-lg p-6 flex flex-col gap-6 animate-in fade-in zoom-in-95 duration-200">
            
            <div className="flex justify-between items-center border-b border-glass-border pb-4">
              <h3 className="text-xl font-bold flex items-center gap-2">
                <KeyRound className="text-brand" size={20} /> Add Configuration
              </h3>
              <button onClick={() => setShowModal(false)} className="text-text-muted hover:text-text-primary">
                <XCircle size={24} />
              </button>
            </div>

            <form onSubmit={handleAddConfig} className="flex flex-col gap-4">
              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Key Variable Name *</label>
                <input 
                  type="text" 
                  autoFocus
                  required
                  placeholder="e.g. API_TIMEOUT_MS"
                  className="bg-background border border-glass-border text-text-primary font-mono text-sm rounded-md px-3 py-2 outline-none focus:border-brand transition-colors uppercase"
                  value={newConfig.config_key}
                  onChange={(e) => setNewConfig({...newConfig, config_key: e.target.value.toUpperCase()})}
                />
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Value *</label>
                <input 
                  type={newConfig.is_secret ? "password" : "text"}
                  required
                  placeholder="Enter value"
                  className="bg-background border border-glass-border text-text-primary font-mono text-sm rounded-md px-3 py-2 outline-none focus:border-brand transition-colors"
                  value={newConfig.config_value}
                  onChange={(e) => setNewConfig({...newConfig, config_value: e.target.value})}
                />
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Description</label>
                <textarea 
                  rows="2"
                  placeholder="What is this configuration used for?"
                  className="bg-background border border-glass-border text-text-primary rounded-md px-3 py-2 outline-none focus:border-brand transition-colors resize-none text-sm"
                  value={newConfig.description}
                  onChange={(e) => setNewConfig({...newConfig, description: e.target.value})}
                ></textarea>
              </div>

              <div className="flex items-center gap-3 pt-2">
                <label className="text-sm font-medium text-text-secondary flex items-center gap-2 cursor-pointer">
                  <input 
                    type="checkbox"
                    className="w-4 h-4 accent-brand cursor-pointer"
                    checked={newConfig.is_secret}
                    onChange={(e) => setNewConfig({...newConfig, is_secret: e.target.checked})}
                  />
                  <span>Is Secret (Encrypted)</span>
                </label>
                <span className="text-xs text-brand ml-auto bg-brand/10 px-2 py-1 rounded">
                  {newConfig.is_secret ? 'Value will be encrypted in the database' : 'Value saved as plaintext'}
                </span>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-glass-border mt-2">
                <button type="button" onClick={() => setShowModal(false)} className="btn btn-glass px-5">Cancel</button>
                <button type="submit" disabled={isSaving} className="btn btn-primary px-5">
                  {isSaving ? 'Saving...' : 'Save Configuration'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}
