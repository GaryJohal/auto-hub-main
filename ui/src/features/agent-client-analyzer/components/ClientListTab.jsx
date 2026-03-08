import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Users, Building, ArrowRight, Bot, DownloadCloud, Search, Play, Settings, Trash2 } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';
import SyncClientsModal from './SyncClientsModal';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function ClientListTab() {
  const navigate = useNavigate();
  const [clients, setClients] = useState([]);
  const [filteredClients, setFilteredClients] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [showSyncModal, setShowSyncModal] = useState(false);

  const fetchClients = async () => {
    try {
      setLoading(true);
      const res = await analyzerClient.get('/clients');
      setClients(res.data?.data || []);
      setFilteredClients(res.data?.data || []);
    } catch (err) {
      console.error('Failed to fetch locally stored clients:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchClients();
  }, []);

  useEffect(() => {
    if (!searchQuery.trim()) {
      setFilteredClients(clients);
    } else {
      setFilteredClients(clients.filter(c => c.name.toLowerCase().includes(searchQuery.toLowerCase())));
    }
  }, [searchQuery, clients]);

  const handleDelete = async (e, clientId) => {
    e.stopPropagation();
    if (window.confirm("Are you sure you want to remove this client? It will no longer be analyzed.")) {
      try {
        await analyzerClient.delete(`/clients/${clientId}`);
        fetchClients();
      } catch (err) {
        console.error("Failed to delete client:", err);
      }
    }
  };

  const handleImportSuccess = (count) => {
    setShowSyncModal(false);
    fetchClients();
  };

  return (
    <div className="animate-in fade-in slide-in-from-bottom-2 duration-300">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
        <h2 className="text-xl font-semibold text-text-primary">Managed Clients</h2>
        
        <div className="flex items-center gap-3 w-full md:w-auto">
          <div className="relative flex-1 md:w-64">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
              <Search size={16} className="text-text-muted" />
            </div>
            <input
              type="text"
              placeholder="Filter clients..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-background-tertiary border border-glass-border text-text-primary rounded-lg pl-10 pr-4 py-2 text-sm outline-none focus:border-brand transition-colors"
            />
          </div>
          
          <button 
            onClick={() => setShowSyncModal(true)}
            className="btn btn-primary px-5 py-2.5 flex items-center gap-2 shadow-md hover:shadow-lg transition-all whitespace-nowrap"
          >
            <DownloadCloud size={18} /> Sync from Source
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
        {loading ? (
           <div className="col-span-full py-20 flex justify-center text-text-muted">
              Loading local clients...
           </div>
        ) : filteredClients.length === 0 ? (
          <div className="col-span-full py-12 text-center text-text-muted">
             No clients matched your search.
          </div>
        ) : (
          filteredClients.map((client) => (
            <div 
              key={client.id} 
              className="glass-panel p-6 flex flex-col gap-4 group hover:border-brand/40 transition-colors relative overflow-hidden"
            >
               <div className="absolute top-0 right-0 p-2 opacity-50 group-hover:opacity-100 transition-opacity">
                  <span className="text-[10px] font-mono tracking-wide uppercase px-2 py-1 rounded bg-background-tertiary border border-glass-border">
                     {client.integration_name || 'Native'}
                  </span>
               </div>
              <div className="flex justify-between items-start">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-md bg-brand/10 text-brand flex items-center justify-center shrink-0">
                    <Building size={20} />
                  </div>
                  <div className="flex flex-col pr-12 min-w-0">
                     <h3 className="font-semibold text-text-primary truncate">{client.name}</h3>
                     <div className="flex items-center gap-2 mt-1">
                       <p className="text-xs text-text-secondary truncate text-left">Ext ID: {client.source_client_id}</p>
                       <span className="text-[10px] text-text-muted">•</span>
                       <span className={`text-[10px] font-medium px-1.5 py-0.5 rounded-full ${Number(client.count) > 0 ? 'bg-brand/20 text-brand' : 'bg-white/5 text-text-muted'}`}>
                          {Number(client.count) || 0} metrics
                       </span>
                     </div>
                  </div>
                </div>
              </div>
              
              <div className="mt-auto pt-4 border-t border-glass-border grid grid-cols-2 gap-2">
                <button 
                  onClick={() => navigate(`clients/${client.id}/report?name=${client.name}`)}
                  disabled={Number(client.count) === 0}
                  className={`col-span-2 py-2.5 flex justify-center items-center gap-2 rounded-lg font-medium transition-all ${
                    Number(client.count) > 0 
                      ? 'bg-brand hover:bg-brand-hover text-white shadow-md' 
                      : 'bg-background-tertiary text-text-muted cursor-not-allowed opacity-50'
                  }`}
                  title={Number(client.count) === 0 ? "Configure metrics first" : "View generated report"}
                >
                  <Play size={16} /> View Report
                </button>
                <button 
                  onClick={() => navigate(`clients/${client.id}`)}
                  className="btn btn-glass py-2 flex justify-center items-center gap-2 text-xs"
                >
                  <Settings size={14} /> Configure
                </button>
                <button 
                  onClick={(e) => handleDelete(e, client.id)}
                  className="btn btn-glass py-2 flex justify-center items-center gap-2 text-xs text-red-400 hover:text-red-300 hover:bg-red-500/10 hover:border-red-500/30"
                >
                  <Trash2 size={14} /> Remove
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      {showSyncModal && (
        <SyncClientsModal 
          onClose={() => setShowSyncModal(false)}
          onImportSuccess={handleImportSuccess}
        />
      )}
    </div>
  );
}
