import { useState, useEffect } from 'react';
import { Users, Building, ArrowRight, Bot, DownloadCloud } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';
import SyncClientsModal from './SyncClientsModal';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function ClientListTab() {
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showSyncModal, setShowSyncModal] = useState(false);

  const fetchClients = async () => {
    try {
      setLoading(true);
      const res = await analyzerClient.get('/clients');
      setClients(res.data?.data || []);
    } catch (err) {
      console.error('Failed to fetch locally stored clients:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchClients();
  }, []);

  const handleImportSuccess = (count) => {
    setShowSyncModal(false);
    fetchClients();
  };

  return (
    <div className="animate-in fade-in slide-in-from-bottom-2 duration-300">
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-xl font-semibold text-text-primary">Managed Clients</h2>
        <button 
          onClick={() => setShowSyncModal(true)}
          className="btn btn-primary px-5 py-2.5 flex items-center gap-2 shadow-md hover:shadow-lg transition-all"
        >
          <DownloadCloud size={18} /> Sync from Source
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
        {loading ? (
           <div className="col-span-full py-20 flex justify-center text-text-muted">
              Loading local clients...
           </div>
        ) : clients.length === 0 ? (
          <div className="col-span-full flex flex-col items-center justify-center p-12 glass-panel text-text-muted">
            <Building size={48} className="mb-4 opacity-50" />
            <p className="text-lg">No clients actively managed.</p>
            <p className="text-sm mt-2">Click "Sync from Source" to securely import clients.</p>
          </div>
        ) : (
          clients.map((client) => (
            <div key={client.id} className="glass-panel p-6 flex flex-col gap-4 group hover:border-brand/40 transition-colors cursor-pointer relative overflow-hidden">
               <div className="absolute top-0 right-0 p-2 opacity-50 group-hover:opacity-100 transition-opacity">
                  <span className="text-[10px] font-mono tracking-wide uppercase px-2 py-1 rounded bg-background-tertiary border border-glass-border">
                     {client.integration_name || 'Native'}
                  </span>
               </div>
              <div className="flex justify-between items-start">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-md bg-brand/10 text-brand flex items-center justify-center">
                    <Building size={20} />
                  </div>
                  <div className="flex flex-col pr-12">
                     <h3 className="font-semibold text-text-primary truncate">{client.name}</h3>
                     <p className="text-xs text-text-secondary truncate">Ext ID: {client.source_client_id}</p>
                  </div>
                </div>
              </div>
              
              <div className="mt-auto pt-4 border-t border-glass-border flex justify-between items-center">
                <span className="text-xs text-text-muted">Click to configure</span>
                <ArrowRight size={16} className="text-text-secondary group-hover:text-brand transition-colors" />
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
