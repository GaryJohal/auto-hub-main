import { useState, useEffect } from 'react';
import { XCircle, CheckSquare, Square, Download, Search, AlertCircle, Play, Filter, RefreshCw, ChevronDown } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function SyncClientsModal({ onClose, onImportSuccess }) {
  const [sourceConfig, setSourceConfig] = useState(null);
  
  const [loading, setLoading] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState(null);
  const [syncWithConnectwise, setSyncWithConnectwise] = useState(false);
  
  // null indicates we haven't fetched yet
  const [clients, setClients] = useState(null); 
  const [searchQuery, setSearchQuery] = useState('');
  
  const [selectedIds, setSelectedIds] = useState(new Set());

  // Backend Filter Parameters
  const [filters, setFilters] = useState({
    search: '',
    includeinactive: false,
    page_no: 1
  });
  
  // Custom SQL Setup
  const [useSql, setUseSql] = useState(false);
  const [sqlQuery, setSqlQuery] = useState("SELECT aarea as id, aareadesc as name FROM Area");
  
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  // 1. On Mount: Find out what integration source we are talking to
  useEffect(() => {
    const fetchSource = async () => {
      try {
        const res = await analyzerClient.get('/clients/source');
        setSourceConfig(res.data?.source || 'unknown');
      } catch (err) {
        console.error('Failed to detect source', err);
        setSourceConfig('unknown');
      }
    };
    fetchSource();
  }, []);

  // 2. Form Submission: Fetch from Source
  const handleSyncSource = async (isLoadMore = false) => {
      try {
        if (isLoadMore) setLoadingMore(true);
        else setLoading(true);
        setError(null);
        
        const currentFilters = { 
          ...filters, 
        };
        
        let targetParams = { ...currentFilters };
        if (useSql && (sourceConfig === 'halo-psa' || sourceConfig === 'halopsa')) {
           targetParams = { sql_query: sqlQuery };
        }
        
        // Pass dynamic keyword arguments directly to backend Tool payload
        const payload = {
            params: targetParams
        };
        
        const res = await analyzerClient.post('/clients/sync', payload);
        
        let fetchedClients = res.data?.data;
        
        // Unpack new pagination structure if found
        if (fetchedClients && !Array.isArray(fetchedClients) && Array.isArray(fetchedClients.clients)) {
            fetchedClients = fetchedClients.clients;
        }

        if (!fetchedClients && Array.isArray(res.data)) {
            fetchedClients = res.data;
        }

        if (Array.isArray(fetchedClients)) {
           if (isLoadMore) {
             setClients(prev => [...prev, ...fetchedClients]);
             setFilters(currentFilters);
           } else {
             setClients(fetchedClients);
             setFilters(currentFilters);
             // Select the newly loaded by default like before
             setSelectedIds(new Set(fetchedClients.map(c => c.id)));
           }
           
           // If we get back exactly 50 or more, there might be another page
           setHasMore(false);
        } else {
           throw new Error("Invalid response format from sync endpoint.");
        }
        
      } catch (err) {
        console.error('Error fetching source clients:', err);
        setError(err.response?.data?.detail || err.message || 'Failed to sync clients from source.');
      } finally {
        setLoading(false);
        setLoadingMore(false);
      }
  };

  const handleToggleSelectAll = () => {
    if (selectedIds.size === filteredClients.length) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(filteredClients.map(c => c.id)));
    }
  };

  const handleToggleSelect = (clientId) => {
    const newSelected = new Set(selectedIds);
    if (newSelected.has(clientId)) {
      newSelected.delete(clientId);
    } else {
      newSelected.add(clientId);
    }
    setSelectedIds(newSelected);
  };

  const handleImport = async () => {
    if (selectedIds.size === 0 || !clients) return;
    
    const selectedClients = clients.filter(c => selectedIds.has(c.id));
    
    try {
      setImporting(true);
      setError(null);
      
      const payload = {
        clients_data: selectedClients,
        sync_with_connectwise: syncWithConnectwise
      };
      
      const res = await analyzerClient.post('/clients/import', payload);
      
      if (res.data?.success) {
        onImportSuccess(selectedClients.length);
      } else {
        throw new Error(res.data?.error || "Import failed.");
      }
      
    } catch (err) {
      console.error('Import error:', err);
      setError(err.response?.data?.detail?.error || err.message || 'Failed to import selected clients.');
      setImporting(false);
    }
  };

  const filteredClients = clients ? clients.filter(c => 
    c.name?.toLowerCase().includes(searchQuery.toLowerCase())
  ) : [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
      <div className="glass-panel w-full max-w-2xl max-h-[90vh] flex flex-col animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex justify-between items-center p-6 border-b border-glass-border">
          <h3 className="text-xl font-bold flex items-center gap-2 text-text-primary">
            <Download className="text-brand" size={24} /> Sync Clients from Integration
          </h3>
          <button onClick={onClose} disabled={importing} className="text-text-muted hover:text-text-primary transition-colors disabled:opacity-50">
            <XCircle size={24} />
          </button>
        </div>

        {/* Body Content */}
        <div className="flex-1 overflow-hidden flex flex-col p-6 gap-6">
          
          {error && (
            <div className="p-4 bg-red-500/10 border border-red-500/20 text-red-400 rounded-lg flex items-start gap-3">
              <AlertCircle size={20} className="shrink-0 mt-0.5" />
              <div className="text-sm">{error}</div>
            </div>
          )}

          {/* Pre-Sync Filter Form */}
          {!clients && (
              <div className="flex flex-col gap-4">
                  <div className="p-4 rounded-xl bg-background-tertiary/50 border border-glass-border">
                
                      <h4 className="flex items-center gap-2 font-medium text-brand mb-4">
                          <Filter size={18} /> API Fetch Parameters
                      </h4>
                      
                      {!sourceConfig ? (
                          <div className="text-sm text-text-muted">Detecting integration source...</div>
                      ) : (
                          <div className="flex flex-col gap-4">
                             {/* Halo PSA Specific params */}
                             {(sourceConfig === 'halo-psa' || sourceConfig === 'halopsa') ? (
                                <>
                                  {/* Toggle SQL Mode */}
                                  <div className="flex items-center gap-3 mb-2 p-3 bg-white/5 border border-glass-border rounded-lg">
                                    <label className="text-sm font-medium text-text-secondary flex-1">Data Retrieval Method - HALO PSA</label>

                                    
                                    
                                    <div className="flex bg-background-tertiary rounded-lg p-1 border border-glass-border">
                                       <button 
                                         className={`px-3 py-1.5 text-xs font-medium rounded-md transition-all ${!useSql ? 'bg-brand text-white shadow-sm' : 'text-text-muted hover:text-text-primary'}`}
                                         onClick={() => setUseSql(false)}
                                       >
                                         Standard UI
                                       </button>
                                       <button 
                                         className={`px-3 py-1.5 text-xs font-medium rounded-md transition-all ${useSql ? 'bg-brand text-white shadow-sm' : 'text-text-muted hover:text-text-primary'}`}
                                         onClick={() => setUseSql(true)}
                                       >
                                         Raw SQL
                                       </button>
                                    </div>
                                  </div>
                                  
                                    <span className='text-xs'>Standard UI fetches top 1000 clients, for more control use Raw SQL</span>

                                  {!useSql ? (
                                    <div className="animate-in fade-in slide-in-from-top-1">
                                      <div className="flex flex-col gap-1">
                                          <label className="text-sm text-text-secondary">Search Keyword</label>
                                          <input 
                                              type="text" 
                                              value={filters.search}
                                              onChange={e => setFilters(f => ({ ...f, search: e.target.value }))}
                                              placeholder="e.g. Acme Corp..."
                                              className="bg-background-tertiary border border-glass-border text-text-primary rounded-lg px-3 py-2 text-sm outline-none focus:border-brand"
                                          />
                                      </div>
                                      <label className="flex items-center gap-2 text-sm text-text-secondary cursor-pointer mt-2">
                                          <input 
                                              type="checkbox"
                                              checked={filters.includeinactive}
                                              onChange={e => setFilters(f => ({ ...f, includeinactive: e.target.checked }))}
                                              className="w-4 h-4 rounded border-glass-border bg-background-tertiary accent-brand"
                                          />
                                          Include Inactive Customers
                                      </label>
                                    </div>
                                  ) : (
                                    <div className="animate-in fade-in slide-in-from-bottom-1 flex flex-col gap-2">
                                       <label className="text-sm text-text-secondary">Custom SQL Query</label>
                                       <div className="text-xs text-brand/80 bg-brand/10 p-2 rounded border border-brand/20">The statement must alias a client ID column as <code>id</code> and a name column as <code>name</code>. Example:</div>
                                       <textarea
                                         rows="4"
                                         value={sqlQuery}
                                         onChange={e => setSqlQuery(e.target.value)}
                                         className="bg-black/50 border border-glass-border font-mono text-emerald-400 text-xs rounded-lg px-3 py-2 outline-none focus:border-brand resize-none"
                                         placeholder="SELECT client_id as id, aclientname as name FROM client"
                                       />
                                    </div>
                                  )}
                                </>
                             ) : (
                                <p className="text-sm text-text-muted">No specific frontend filter parameters built yet for '{sourceConfig}'. Proceed to fetch.</p>
                             )}
                          </div>
                      )}
                  </div>
                  
                  <button 
                      onClick={() => handleSyncSource(false)}
                      disabled={!sourceConfig || loading}
                      className="btn btn-primary px-6 py-2.5 flex items-center justify-center gap-2 mt-2 shadow-md w-full"
                  >
                      {loading ? (
                          <><div className="w-5 h-5 border-2 border-white/20 border-t-white rounded-full animate-spin"></div> Connecting...</>
                      ) : (
                          <><RefreshCw size={18} /> Fetch Clients List</>
                      )}
                  </button>
              </div>
          )}

          {/* Client List Selector (post fetch) */}
          {clients && (
            <div className="flex-1 overflow-hidden flex flex-col gap-4 animate-in fade-in">
              <div className="flex items-center justify-between mb-2">
                 <div className="text-sm font-medium text-text-secondary">
                   Fetched Clients ({clients.length})
                 </div>
                 <button 
                   onClick={() => { setClients(null); setFilters(f => ({ ...f, page_no: 1 })); setHasMore(false); }}
                   className="text-xs text-brand hover:underline flex items-center gap-1"
                 >
                   <Filter size={14} /> Change API Filters
                 </button>
               </div>

               <div className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    id="sync_with_connectwise"
                    checked={syncWithConnectwise}
                    onChange={(e) => setSyncWithConnectwise(e.target.checked)}
                    className="w-4 h-4 rounded border-glass-border bg-background-tertiary accent-brand cursor-pointer"
                  />

                  <label
                    htmlFor="sync_with_connectwise"
                    className="text-sm font-medium text-text-secondary cursor-pointer"
                  >
                    Sync with ConnectWise
                  </label>
                </div>
               
               <div className="flex items-center gap-4 border-b border-glass-border pb-4">
                 <div className="relative flex-1">
                   <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                     <Search size={16} className="text-text-muted" />
                   </div>
                   <input
                     type="text"
                     placeholder="Filter fetched clients locally..."
                     value={searchQuery}
                     onChange={(e) => setSearchQuery(e.target.value)}
                     className="w-full bg-background-tertiary border border-glass-border text-text-primary rounded-lg pl-10 pr-4 py-2 text-sm outline-none focus:border-brand transition-colors"
                   />
                 </div>
                 
                 <button 
                   onClick={handleToggleSelectAll}
                   className="flex items-center gap-2 px-3 py-2 text-sm font-medium text-text-secondary hover:text-text-primary hover:bg-white/5 rounded-md transition-colors"
                 >
                   {selectedIds.size === filteredClients.length && filteredClients.length > 0 ? (
                     <><CheckSquare size={18} className="text-brand" /> Deselect All</>
                   ) : (
                     <><Square size={18} /> Select All</>
                   )}
                 </button>
              </div>

              <div className="flex-1 overflow-y-auto pr-2 custom-scrollbar">
                {filteredClients.length === 0 ? (
                  <div className="text-center py-12 text-text-muted">
                    <p>No clients matched your fetch/filter.</p>
                    <button onClick={() => { setClients(null); setFilters(f => ({ ...f, page_no: 1 })); setHasMore(false); }} className="text-brand hover:underline text-sm mt-3">Try different API parameters</button>
                  </div>
                ) : (
                  <>
                    <div className="flex flex-col gap-2">
                      {filteredClients.map(client => {
                        const isSelected = selectedIds.has(client.id);
                        return (
                          <div 
                            key={client.id}
                            onClick={() => handleToggleSelect(client.id)}
                            className={`flex items-center gap-4 p-3 rounded-lg border cursor-pointer transition-colors ${
                              isSelected 
                                ? 'bg-brand/10 border-brand/30' 
                                : 'bg-background-tertiary/50 border-glass-border hover:bg-white/5 hover:border-white/10'
                            }`}
                          >
                            <div className="shrink-0 text-brand">
                              {isSelected ? <CheckSquare size={20} /> : <Square size={20} className="text-text-muted" />}
                            </div>
                            <div className="flex-1 min-w-0">
                              <h4 className="font-medium text-text-primary text-sm truncate">{client.name}</h4>
                              <p className="text-xs text-text-secondary truncate">ID: {client.id} {client.industry ? `• ${client.industry}` : ''}</p>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                    {hasMore && (
                      <div className="mt-4 flex justify-center pb-4">
                        <button 
                          onClick={() => handleSyncSource(true)}
                          disabled={loadingMore}
                          className="px-4 py-2 text-sm text-brand border border-brand/30 hover:bg-brand/10 rounded-lg flex items-center gap-2 transition-colors disabled:opacity-50"
                        >
                          {loadingMore ? (
                            <><div className="w-4 h-4 border-2 border-brand/20 border-t-brand rounded-full animate-spin"></div> Loading...</>
                          ) : (
                            <><ChevronDown size={16} /> Load More Clients</>
                          )}
                        </button>
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          )}

        </div>

        {/* Footer Actions */}
        <div className="p-6 border-t border-glass-border flex items-center justify-between bg-background-tertiary/50 rounded-b-xl">
          <div className="text-sm text-text-secondary">
            {clients && !error && (
              <span><strong className="text-text-primary">{selectedIds.size}</strong> of {filteredClients.length} clients selected</span>
            )}
          </div>
          <div className="flex gap-3">
            <button 
              onClick={onClose} 
              disabled={importing}
              className="btn btn-glass px-5 py-2.5 disabled:opacity-50"
            >
              Cancel
            </button>
            <button 
              onClick={handleImport}
              disabled={loading || !!error || selectedIds.size === 0 || importing || !clients}
              className="btn btn-primary px-6 py-2.5 flex items-center gap-2 shadow-md disabled:opacity-50"
            >
              {importing ? (
                <><div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin"></div> Importing...</>
              ) : (
                <><Download size={18} /> Import Selected</>
              )}
            </button>
          </div>
        </div>

      </div>
    </div>
  );
}
