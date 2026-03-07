import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Server, Zap, Database, ArrowRight, Bot, XCircle, Settings } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';

const hubClient = createAgentClient('automation-hub-service');

const getIconComponent = (iconStr) => {
  switch (iconStr?.toLowerCase()) {
    case 'database': return Database;
    case 'zap': return Zap;
    case 'server': return Server;
    default: return Bot;
  }
};

export default function AppsPage() {
  const navigate = useNavigate();
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  
  // Registration Modal State
  const [showModal, setShowModal] = useState(false);
  const [newAgent, setNewAgent] = useState({ name: '', display_name: '', description: '', tags: '', status: 'In Development' });
  const [isRegistering, setIsRegistering] = useState(false);

  useEffect(() => {
    const fetchAgents = async () => {
      try {
        setLoading(true);
        const res = await hubClient.get('/api/hub/agents');
        setAgents(res.data);
      } catch (err) {
        console.error('Error fetching agents:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchAgents();
  }, []);

  const handleRegisterAgent = async (e) => {
    e.preventDefault();
    if (!newAgent.name) return;
    
    setIsRegistering(true);
    try {
      const tagsArray = newAgent.tags.split(',').map(t => t.trim()).filter(t => t);
      
      const payload = {
        name: newAgent.name,
        display_name: newAgent.display_name || newAgent.name,
        description: newAgent.description,
        icon: 'Bot', // default
        status: newAgent.status,
        version: '1.0.0',
        tags: tagsArray
      };
      
      const res = await hubClient.post('/api/hub/agents', payload);
      setAgents(prev => [res.data, ...prev]);
      setShowModal(false);
      setNewAgent({ name: '', display_name: '', description: '', tags: '', status: 'In Development' });
    } catch (err) {
      console.error('Error registering agent:', err);
      alert('Failed to register agent. Name might already exist.');
    } finally {
      setIsRegistering(false);
    }
  };

  return (
    <div className="p-8">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-bold tracking-tight text-text-primary">Registered Agents</h1>
          <p className="text-text-secondary text-base">Access and manage authenticated microservices.</p>
        </div>
        <button 
          className="btn btn-primary px-6 py-2.5 shadow-md"
          onClick={() => setShowModal(true)}
        >
          <Server size={18} /> Register New Agent
        </button>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-20">
          <div className="w-10 h-10 border-4 border-brand border-t-transparent rounded-full animate-spin"></div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
          {agents.map((agent) => {
            const Icon = getIconComponent(agent.icon);
          return (
            <div 
              key={agent.id} 
              className="glass-panel group relative overflow-hidden p-6 flex flex-col transition-all duration-300 hover:-translate-y-1 hover:border-brand/40 hover:shadow-[0_10px_40px_-10px_rgba(99,102,241,0.2)]"
            >
              {/* Glass Shine Hover Effect */}
              <div className="absolute inset-0 -translate-x-[150%] skew-x-[-20deg] w-1/2 bg-gradient-to-r from-transparent via-white/5 to-transparent transition-transform duration-700 ease-out group-hover:translate-x-[250%] z-0"></div>
              
              <div className="relative z-10 flex justify-between items-start mb-6">
                <div className="w-12 h-12 rounded-xl bg-brand/10 border border-brand/20 flex items-center justify-center text-brand">
                  <Icon size={24} />
                </div>
                
                <div className={`flex items-center gap-2 text-xs font-bold uppercase tracking-wider
                  ${(agent.status === 'Active' || agent.status === 'online') ? 'text-emerald-500' : agent.status === 'In Development' ? 'text-amber-500' : 'text-text-muted'}`}>
                  <span className={`w-2 h-2 rounded-full 
                    ${(agent.status === 'Active' || agent.status === 'online') ? 'bg-emerald-500 shadow-[0_0_8px_theme(colors.emerald.500)]' : agent.status === 'In Development' ? 'bg-amber-500 shadow-[0_0_8px_theme(colors.amber.500)]' : 'bg-text-muted'}`}>
                  </span>
                  {agent.status || 'Unknown'}
                </div>
              </div>
              
              <div className="relative z-10 flex-1 mb-6">
                <h3 className="text-xl font-semibold mb-2 text-text-primary">{agent.display_name || agent.name}</h3>
                <p className="text-text-secondary text-sm leading-relaxed">{agent.description}</p>
              </div>

              <div className="relative z-10 flex flex-wrap gap-2 mb-6">
                {agent.tags?.map(tag => (
                  <span 
                    key={tag} 
                    className="px-3 py-1 text-xs font-medium rounded-full bg-background-tertiary border border-glass-border text-text-secondary"
                  >
                    {tag}
                  </span>
                ))}
              </div>

              <div className="relative z-10 mt-auto pt-4 border-t border-glass-border flex gap-3">
                <button 
                  className="btn btn-glass flex-1 py-2.5 group/btn hover:bg-white/10 hover:border-white/20 text-text-secondary hover:text-text-primary flex items-center justify-center gap-2"
                  onClick={() => navigate(`/agents/${agent.name}`)}
                >
                  Launch App 
                  <ArrowRight size={16} className="transition-transform duration-200 group-hover/btn:translate-x-1" />
                </button>
                <button 
                  className="btn btn-glass flex-1 py-2.5 group/btn hover:bg-white/10 hover:border-white/20 text-text-secondary hover:text-text-primary flex items-center justify-center gap-2"
                  onClick={() => navigate(`/agents/${agent.name}/settings`)}
                  title="Configure Agent"
                >
                  <Settings size={16} className="transition-transform duration-200 group-hover/btn:rotate-90" />
                  Configure
                </button>
              </div>
            </div>
          );
        })}
        {agents.length === 0 && (
          <div className="col-span-1 md:col-span-2 xl:col-span-3 flex flex-col items-center justify-center p-12 glass-panel text-text-muted">
            <Bot size={48} className="mb-4 opacity-50" />
            <p className="text-lg">No agents registered yet.</p>
          </div>
        )}
      </div>
      )}

      {/* Registration Modal Overlay */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
          <div className="glass-panel w-full max-w-lg p-6 flex flex-col gap-6 animate-in fade-in zoom-in-95 duration-200">
            
            <div className="flex justify-between items-center border-b border-glass-border pb-4">
              <h3 className="text-xl font-bold flex items-center gap-2">
                <Server className="text-brand" size={24} /> Register New Agent
              </h3>
              <button onClick={() => setShowModal(false)} className="text-text-muted hover:text-text-primary">
                <XCircle size={24} />
              </button>
            </div>

            <form onSubmit={handleRegisterAgent} className="flex flex-col gap-4">
              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Agent Display Name *</label>
                <input 
                  type="text" 
                  autoFocus
                  required
                  placeholder="e.g. Sales Assistant"
                  className="bg-background border border-glass-border text-text-primary rounded-md px-3 py-2 outline-none focus:border-brand transition-colors"
                  value={newAgent.display_name}
                  onChange={(e) => setNewAgent({...newAgent, display_name: e.target.value})}
                />
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Agent Configuration Key Name *</label>
                <input 
                  type="text" 
                  required
                  placeholder="e.g. agent-sales-bot"
                  className="bg-background border border-glass-border text-text-primary rounded-md px-3 py-2 outline-none focus:border-brand transition-colors"
                  value={newAgent.name}
                  onChange={(e) => setNewAgent({...newAgent, name: e.target.value})}
                />
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Description</label>
                <textarea 
                  rows="3"
                  placeholder="What does this agent do?"
                  className="bg-background border border-glass-border text-text-primary rounded-md px-3 py-2 outline-none focus:border-brand transition-colors resize-none"
                  value={newAgent.description}
                  onChange={(e) => setNewAgent({...newAgent, description: e.target.value})}
                ></textarea>
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Tags (Comma separated)</label>
                <input 
                  type="text" 
                  placeholder="e.g. Node.js, OCR, Beta"
                  className="bg-background border border-glass-border text-text-primary rounded-md px-3 py-2 outline-none focus:border-brand transition-colors"
                  value={newAgent.tags}
                  onChange={(e) => setNewAgent({...newAgent, tags: e.target.value})}
                />
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Status</label>
                <select
                  className="bg-background border border-glass-border text-text-primary rounded-md px-3 py-2 outline-none focus:border-brand transition-colors"
                  value={newAgent.status}
                  onChange={(e) => setNewAgent({...newAgent, status: e.target.value})}
                >
                  <option value="Active">Active</option>
                  <option value="In Development">In Development</option>
                  <option value="Archived">Archived</option>
                  <option value="Suspended">Suspended</option>
                </select>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-glass-border mt-2">
                <button type="button" onClick={() => setShowModal(false)} className="btn btn-glass">Cancel</button>
                <button type="submit" disabled={isRegistering} className="btn btn-primary">
                  {isRegistering ? 'Registering...' : 'Register Agent'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}
