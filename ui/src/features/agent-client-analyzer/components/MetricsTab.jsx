import { useState, useEffect } from 'react';
import { createAgentClient } from '@/lib/apiClient';
import { Settings2, RefreshCw, Terminal, Plus, Trash2, XCircle } from 'lucide-react';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function MetricsTab() {
  const [metrics, setMetrics] = useState([]);
  const [tools, setTools] = useState([]);
  const [sources, setSources] = useState([]);
  const [selectedSourceId, setSelectedSourceId] = useState(null);
  
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncLogs, setSyncLogs] = useState(null);

  // New Metric Form State
  const [showMetricForm, setShowMetricForm] = useState(false);
  const [newMetric, setNewMetric] = useState({ 
    name: '', slug: '', description: '', unit: '',
    output_type: 'scalar',
    default_metric_mode: 'tool',
    
    // Abstracted Processing
    extract_field: '',
    aggregation_type: 'value', // for scalar
    aggregation_field: '', // for scalar
    formula: '',
    key_field: '', // for categorical
    value_field: '', // for categorical/timeseries
    date_field: '', // for timeseries
    sort_order: 'asc', // for timeseries

    // Abstracted Visualization
    chart_type: 'scalar_card',
    x_label: '',
    y_label: '',

    // Derivation remaining as JSON for now (too complex to abstract in phase 1 without a builder)
    default_derivation_config: '{}'
  });

  useEffect(() => {
    fetchMetrics();
    fetchSources();
  }, []);

  const fetchMetrics = async () => {
    try {
      const res = await analyzerClient.get('/api/proxy/metric-definitions/');
      setMetrics(res.data);
    } catch (err) {
      console.error("Failed to fetch metric definitions:", err);
    }
  };

  const fetchSources = async () => {
    try {
      const res = await analyzerClient.get('/api/proxy/integration-sources/');
      const sourceList = res.data || [];
      setSources(sourceList);

      let defaultSource = sourceList.find(src => src.name === 'nable_ncentral');
      if (!defaultSource) {
        defaultSource = sourceList.find(src => String(src.display_name).toLowerCase().includes('n-able'));
      }
      if (!defaultSource && sourceList.length > 0) {
        defaultSource = sourceList[0];
      }

      if (defaultSource) {
        setSelectedSourceId(defaultSource.id);
        fetchTools(defaultSource.id);
      }
    } catch (err) {
      console.error("Failed to fetch integration sources:", err);
      fetchTools();
    }
  };

  const fetchTools = async (sourceId = selectedSourceId) => {
    try {
      let url = '/api/proxy/integration-tools/';
      if (sourceId) {
        url += `?source_id=${encodeURIComponent(sourceId)}`;
      }
      const res = await analyzerClient.get(url);
      setTools(res.data);
    } catch (err) {
      console.error("Failed to fetch tools:", err);
    }
  };

  const syncTools = async () => {
    setIsSyncing(true);
    setSyncLogs("Starting synchronization procedure...");
    try {
      const res = await analyzerClient.post('/api/proxy/integration-tools/sync');
      setSyncLogs(res.data.logs || "Sync complete, no logs returned.");
      fetchTools(selectedSourceId); // Refresh the list
    } catch (err) {
      console.error("Failed to sync tools:", err);
      const errorText = err.response?.data?.detail || err.response?.data?.logs || err.message;
      setSyncLogs(`Error during sync:\n${errorText}`);
    } finally {
      setIsSyncing(false);
    }
  };

  const handleSourceChange = (event) => {
    const sourceId = event.target.value;
    setSelectedSourceId(sourceId);
    fetchTools(sourceId);
  };

  const handleCreateMetric = async (e) => {
    e.preventDefault();
    try {
      // Assemble Processing Config
      let processingObj = {};
      
      if (newMetric.extract_field) {
         processingObj.extract_field = newMetric.extract_field;
      }

      if (newMetric.output_type === 'scalar') {
         if (newMetric.aggregation_type !== 'value') {
            processingObj.aggregation = {
               type: newMetric.aggregation_type,
               field: newMetric.aggregation_field || null
            };
         }
         if (newMetric.formula) processingObj.formula = newMetric.formula;
      } else if (newMetric.output_type === 'categorical') {
         processingObj.categorical = {
            key_field: newMetric.key_field,
            value_field: newMetric.value_field,
            aggregate_duplicates: 'sum'
         };
      } else if (newMetric.output_type === 'timeseries') {
          processingObj.timeseries = {
             date_field: newMetric.date_field,
             value_field: newMetric.value_field,
             sort: newMetric.sort_order
          };
      }

      // Assemble Visualisation Config
      const visObj = { chart_type: newMetric.chart_type };
      if (newMetric.x_label) visObj.x_label = newMetric.x_label;
      if (newMetric.y_label) visObj.y_label = newMetric.y_label;

      let derivationObj = {};
      try { derivationObj = JSON.parse(newMetric.default_derivation_config); } catch (e) { alert("Invalid Derivation JSON"); return; }

      await analyzerClient.post('/api/proxy/metric-definitions/', {
        name: newMetric.name,
        slug: newMetric.slug,
        description: newMetric.description,
        unit: newMetric.unit,
        output_type: newMetric.output_type,
        default_metric_mode: newMetric.default_metric_mode,
        default_processing_config: processingObj,
        default_visualisation_config: visObj,
        default_derivation_config: derivationObj,
        is_active: true
      });

      // Reset Form
      setNewMetric({ 
        name: '', slug: '', description: '', unit: '',
        output_type: 'scalar', default_metric_mode: 'tool',
        extract_field: '', aggregation_type: 'value', aggregation_field: '', formula: '',
        key_field: '', value_field: '', date_field: '', sort_order: 'asc',
        chart_type: 'scalar_card', x_label: '', y_label: '',
        default_derivation_config: '{}' 
      });
      setShowMetricForm(false);
      fetchMetrics();
    } catch (err) {
      alert("Failed to create metric: " + (err.response?.data?.detail || err.message));
    }
  };

  const handleDeleteMetric = async (id, isSystem) => {
    if (isSystem) {
      alert("Cannot delete system metrics.");
      return;
    }
    if (!window.confirm("Are you sure you want to delete this metric definition?")) return;
    
    try {
      await analyzerClient.delete(`/api/proxy/metric-definitions/${id}/`);
      fetchMetrics();
    } catch (err) {
      alert("Failed to delete metric: " + (err.response?.data?.detail || err.message));
    }
  };

  return (
    <div className="animate-in fade-in slide-in-from-bottom-2 duration-300">
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-8">
        
        {/* LEFT COLUMN: Metric Definitions */}
        <div className="flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Settings2 className="text-brand" size={24} />
              <h2 className="text-xl font-semibold text-text-primary">Global Metric Definitions</h2>
            </div>
            <button
              onClick={() => setShowMetricForm(true)}
              className="btn-primary py-2 px-4 flex items-center gap-2 text-sm"
            >
              <Plus size={16} /> New Metric
            </button>
          </div>

          {/* New Metric Modal Overlay */}
          {showMetricForm && (
            <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-in fade-in duration-300">
              <div className="glass-panel w-full max-w-4xl max-h-[90vh] overflow-y-auto border-brand/40 shadow-2xl flex flex-col relative animate-in zoom-in-95 duration-200">
                
                {/* Modal Header */}
                <div className="sticky top-0 bg-[#09090b]/90 backdrop-blur-md p-5 border-b border-glass-border flex items-center justify-between z-10">
                  <div className="flex items-center gap-2 text-brand">
                    <Plus size={20} />
                    <h3 className="text-lg font-semibold">Create New Metric Definition</h3>
                  </div>
                  <button 
                    onClick={() => setShowMetricForm(false)}
                    className="p-2 text-text-muted hover:text-white transition-colors hover:bg-white/10 rounded-lg"
                  >
                    <XCircle size={24} />
                  </button>
                </div>

                <form onSubmit={handleCreateMetric} className="p-8 flex flex-col gap-8">
                  
                  {/* Section 1: Identity */}
                  <div className="flex flex-col gap-4">
                    <div className="text-xs font-bold text-brand uppercase tracking-wider">1. Basic Identity</div>
                    <div className="grid grid-cols-2 gap-6">
                      <div className="flex flex-col gap-1">
                        <label className="text-xs text-text-secondary">Metric Name</label>
                        <input required className="input-glass text-lg" placeholder="e.g. Monthly Active Users" value={newMetric.name} onChange={e => {
                           const val = e.target.value;
                           const slug = val.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
                           setNewMetric({...newMetric, name: val, slug});
                        }} />
                      </div>
                      <div className="flex flex-col gap-1">
                        <label className="text-xs text-text-secondary">Identifier (Derived Slug)</label>
                        <input required className="input-glass bg-white/5 cursor-not-allowed text-text-muted font-mono" placeholder="e.g. monthly_active_users" value={newMetric.slug} disabled title="Auto-derived from name" />
                      </div>
                    </div>
                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Description</label>
                      <input className="input-glass" placeholder="Briefly describe what this metric represents..." value={newMetric.description} onChange={e => setNewMetric({...newMetric, description: e.target.value})} />
                    </div>
                  </div>

                  {/* Section 2: Behavior & Output */}
                  <div className="flex flex-col gap-4">
                    <div className="text-xs font-bold text-brand uppercase tracking-wider">2. Type & Behavior</div>
                    <div className="grid grid-cols-3 gap-6">
                      <div className="flex flex-col gap-1">
                        <label className="text-xs text-text-secondary">Output Type</label>
                        <select className="input-glass" value={newMetric.output_type} onChange={e => {
                           const type = e.target.value;
                           const newChart = type === 'scalar' ? 'scalar_card' : type === 'categorical' ? 'bar' : 'line';
                           setNewMetric({...newMetric, output_type: type, chart_type: newChart});
                        }}>
                          <option value="scalar">Scalar (Single Number)</option>
                          <option value="categorical">Categorical (Key/Value Distribution)</option>
                          <option value="timeseries">Timeseries (Over Time)</option>
                        </select>
                      </div>
                      <div className="flex flex-col gap-1">
                        <label className="text-xs text-text-secondary">Computation Mode</label>
                        <select className="input-glass" value={newMetric.default_metric_mode} onChange={e => setNewMetric({...newMetric, default_metric_mode: e.target.value})}>
                          <option value="tool">Tool-Driven (Fetched from Log Sources)</option>
                          <option value="derived">Derived (Computed from other metrics)</option>
                        </select>
                      </div>
                      <div className="flex flex-col gap-1">
                        <label className="text-xs text-text-secondary">Unit / Symbol</label>
                        <select className="input-glass" value={newMetric.unit} onChange={e => setNewMetric({...newMetric, unit: e.target.value})}>
                           <option value="">None (Raw Number)</option>
                           <option value="count">Count (Count)</option>
                           <option value="%">Percentage (%)</option>
                           <option value="probability">Probability (0-1)</option>
                           <option value="minutes">Minutes</option>
                           <option value="hours">Hours</option>
                           <option value="days">Days</option>
                           <option value="bytes">Bytes</option>
                           <option value="mb">MB</option>
                           <option value="gb">GB</option>
                           <option value="$">Currency ($)</option>
                        </select>
                      </div>
                    </div>
                  </div>

                  <div className="w-full h-px bg-glass-border" />

                  {/* Section 3: Data Processing */}
                  <div className="flex flex-col gap-4">
                    <div className="text-xs font-bold text-brand uppercase tracking-wider">3. Data Processing Configuration</div>
                    
                    {newMetric.default_metric_mode === 'tool' ? (
                       <div className="flex flex-col gap-6">
                         <div className="flex flex-col gap-1">
                            <label className="text-xs text-text-secondary">Extract Path (Dot-notation to reach your data in the tool JSON)</label>
                            <input className="input-glass font-mono text-sm" placeholder="e.g. data.results or body.user_count" value={newMetric.extract_field} onChange={e => setNewMetric({...newMetric, extract_field: e.target.value})} />
                            <p className="text-[10px] text-text-muted">If empty, we use the root object.</p>
                         </div>

                         {newMetric.output_type === 'scalar' && (
                            <div className="grid grid-cols-3 gap-6">
                               <div className="flex flex-col gap-1">
                                  <label className="text-xs text-text-secondary">Aggregation Type</label>
                                  <select className="input-glass" value={newMetric.aggregation_type} onChange={e => setNewMetric({...newMetric, aggregation_type: e.target.value})}>
                                     <option value="value">Direct Value (No Aggregation)</option>
                                     <option value="sum">Sum Array Fields</option>
                                     <option value="avg">Average Array Fields</option>
                                     <option value="count">Count Entries in Array</option>
                                  </select>
                               </div>
                               <div className="flex flex-col gap-1">
                                  <label className="text-xs text-text-secondary">Field to Aggregate</label>
                                  <input className="input-glass" placeholder="e.g. latency" value={newMetric.aggregation_field} onChange={e => setNewMetric({...newMetric, aggregation_field: e.target.value})} disabled={newMetric.aggregation_type === 'value'} />
                               </div>
                               <div className="flex flex-col gap-1">
                                   <label className="text-xs text-text-secondary">Math Post-Formula</label>
                                   <input className="input-glass font-mono" placeholder="e.g. x / 1024" value={newMetric.formula} onChange={e => setNewMetric({...newMetric, formula: e.target.value})} />
                               </div>
                            </div>
                         )}

                         {newMetric.output_type === 'categorical' && (
                            <div className="grid grid-cols-2 gap-6">
                               <div className="flex flex-col gap-1">
                                  <label className="text-xs text-text-secondary">Key (Label) Field</label>
                                  <input required className="input-glass" placeholder="e.g. status_code" value={newMetric.key_field} onChange={e => setNewMetric({...newMetric, key_field: e.target.value})} />
                               </div>
                               <div className="flex flex-col gap-1">
                                  <label className="text-xs text-text-secondary">Value (Numeric) Field</label>
                                  <input required className="input-glass" placeholder="e.g. frequency" value={newMetric.value_field} onChange={e => setNewMetric({...newMetric, value_field: e.target.value})} />
                               </div>
                            </div>
                         )}

                         {newMetric.output_type === 'timeseries' && (
                            <div className="grid grid-cols-2 gap-6">
                               <div className="flex flex-col gap-1">
                                  <label className="text-xs text-text-secondary">Timestamp (Date) Field</label>
                                  <input required className="input-glass" placeholder="e.g. created_at" value={newMetric.date_field} onChange={e => setNewMetric({...newMetric, date_field: e.target.value})} />
                               </div>
                               <div className="flex flex-col gap-1">
                                  <label className="text-xs text-text-secondary">Observation Value Field</label>
                                  <input required className="input-glass" placeholder="e.g. value" value={newMetric.value_field} onChange={e => setNewMetric({...newMetric, value_field: e.target.value})} />
                               </div>
                            </div>
                         )}
                       </div>
                    ) : (
                       <div className="flex flex-col gap-1">
                        <label className="text-xs text-text-secondary">Derivation Definition (JSON Logic)</label>
                        <textarea 
                          className="input-glass font-mono text-xs min-h-[120px]" 
                          placeholder='{"expression": "metric_a / metric_b", "metrics": ["metric_a", "metric_b"]}' 
                          value={newMetric.default_derivation_config} 
                          onChange={e => setNewMetric({...newMetric, default_derivation_config: e.target.value})} 
                        />
                        <p className="text-[10px] text-text-muted">Specify the variables and expression to compute this from other metrics.</p>
                      </div>
                    )}
                  </div>

                  <div className="w-full h-px bg-glass-border" />

                  {/* Section 4: Visuals */}
                  <div className="flex flex-col gap-4">
                    <div className="text-xs font-bold text-brand uppercase tracking-wider">4. Presentation & Visualization</div>
                    <div className="grid grid-cols-3 gap-6">
                       <div className="flex flex-col gap-1">
                          <label className="text-xs text-text-secondary">Visualization Format</label>
                          <select className="input-glass" value={newMetric.chart_type} onChange={e => setNewMetric({...newMetric, chart_type: e.target.value})}>
                             {newMetric.output_type === 'scalar' && <option value="scalar_card">Big Number Card</option>}
                             {newMetric.output_type === 'scalar' && <option value="table">Table Row</option>}
                             {newMetric.output_type === 'categorical' && (
                                <>
                                  <option value="bar">Bar Chart</option>
                                  <option value="pie">Pie Chart</option>
                                  <option value="donut">Donut Chart</option>
                                </>
                             )}
                             {newMetric.output_type === 'timeseries' && (
                                <>
                                  <option value="line">Line Chart</option>
                                  <option value="bar">Bar Chart</option>
                                </>
                             )}
                          </select>
                       </div>
                       <div className="flex flex-col gap-1">
                          <label className="text-xs text-text-secondary">X-Axis Title</label>
                          <input className="input-glass" placeholder="e.g. Time Period" value={newMetric.x_label} onChange={e => setNewMetric({...newMetric, x_label: e.target.value})} disabled={newMetric.output_type === 'scalar'} />
                       </div>
                       <div className="flex flex-col gap-1">
                           <label className="text-xs text-text-secondary">Y-Axis Title</label>
                           <input className="input-glass" placeholder="e.g. Counts" value={newMetric.y_label} onChange={e => setNewMetric({...newMetric, y_label: e.target.value})} disabled={newMetric.output_type === 'scalar'} />
                       </div>
                    </div>
                  </div>

                  {/* Modal Footer Controls */}
                  <div className="flex justify-end gap-3 pt-6 border-t border-glass-border">
                    <button type="button" onClick={() => setShowMetricForm(false)} className="px-6 py-2.5 rounded-lg text-primary border border-glass-border hover:bg-white/5 transition-colors text-sm font-medium">Cancel</button>
                    <button type="submit" className="px-10 py-2.5 rounded-lg btn-primary py-2 px-4 flex items-center gap-2 text-sm">Register Metric Definition</button>
                  </div>

                </form>
              </div>
            </div>
          )}

          <div className="glass-panel overflow-hidden border-white/5">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-glass-border bg-white/5">
                    <th className="p-4 font-medium text-sm text-text-secondary">Metric Name</th>
                    <th className="p-4 font-medium text-sm text-text-secondary">Unit</th>
                    <th className="p-4 font-medium text-sm text-text-secondary">Type</th>
                    <th className="p-4 font-medium text-sm text-text-secondary text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-glass-border text-sm">
                  {metrics.map(metric => (
                    <tr key={metric.id} className="hover:bg-white/5 transition-colors">
                      <td className="p-4">
                        <div className="font-medium text-text-primary">{metric.name}</div>
                        <div className="text-xs text-text-muted">{metric.slug}</div>
                      </td>
                      <td className="p-4 text-text-secondary">{metric.unit || '—'}</td>
                      <td className="p-4">
                        <div className="flex gap-2 items-center">
                           {metric.is_system ? (
                           <span className="text-xs text-indigo-400 bg-indigo-400/10 px-2 py-1 rounded-md border border-indigo-400/20">System</span>
                           ) : (
                           <span className="text-xs text-emerald-400 bg-emerald-400/10 px-2 py-1 rounded-md border border-emerald-400/20">Custom</span>
                           )}
                           <span className="text-xs text-text-muted border border-white/10 px-2 py-1 rounded-md capitalize">
                           {metric.default_metric_mode || 'tool'}
                           </span>
                           {metric.output_type && (
                              <span className="text-xs text-amber-400 border border-amber-400/20 bg-amber-400/10 px-2 py-1 rounded-md capitalize">
                              {metric.output_type}
                              </span>
                           )}
                        </div>
                      </td>
                      <td className="p-4 text-right">
                        {!metric.is_system && (
                          <button onClick={() => handleDeleteMetric(metric.id, metric.is_system)} className="text-red-400 hover:text-red-300 transition-colors p-2 rounded-lg hover:bg-white/5">
                            <Trash2 size={16} />
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {metrics.length === 0 && (
                    <tr>
                      <td colSpan="4" className="p-8 text-center text-text-muted">No metrics found.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN: Integration Tools */}
        <div className="flex flex-col gap-6">
          <div className="flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Terminal className="text-brand" size={24} />
                <h2 className="text-xl font-semibold text-text-primary">Integration Tools</h2>
              </div>
              <button
                onClick={syncTools}
                disabled={isSyncing}
                className="btn-primary py-2 px-4 flex items-center gap-2 text-sm disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <RefreshCw size={16} className={isSyncing ? "animate-spin" : ""} /> 
                {isSyncing ? 'Syncing...' : 'Sync Scripts Now'}
              </button>
            </div>
            {sources.length > 0 && (
              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Integration Source</label>
                <select
                  className="input-glass max-w-xs"
                  value={selectedSourceId || ''}
                  onChange={handleSourceChange}
                >
                  {sources.map(source => (
                    <option key={source.id} value={source.id}>
                      {source.display_name || source.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {/* Sync Terminal Block */}
          {(syncLogs || isSyncing) && (
            <div className="glass-panel p-4 bg-black/40 border-glass-border font-mono text-xs text-emerald-400 h-64 overflow-y-auto w-full relative group">
              <button 
                onClick={() => setSyncLogs(null)}
                className="absolute top-2 right-2 p-1 bg-white/10 rounded border border-white/20 text-white hover:bg-white/20 opacity-0 group-hover:opacity-100 transition-opacity"
              >
                Clear
              </button>
              <pre className="whitespace-pre-wrap">{syncLogs}</pre>
            </div>
          )}

          <div className="glass-panel overflow-hidden">
             <div className="overflow-x-auto max-h-[600px] overflow-y-auto">
              <table className="w-full text-left border-collapse">
                <thead className="sticky top-0 bg-background/80 backdrop-blur-md z-10">
                  <tr className="border-b border-glass-border">
                    <th className="p-4 font-medium text-sm text-text-secondary">Function Name</th>
                    <th className="p-4 font-medium text-sm text-text-secondary">Display Name</th>
                    <th className="p-4 font-medium text-sm text-text-secondary">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-glass-border text-sm">
                  {tools.map(tool => (
                    <tr key={tool.id} className={`hover:bg-white/5 transition-colors ${!tool.is_active ? 'opacity-50' : ''}`}>
                      <td className="p-4">
                        <div className="font-medium text-text-primary font-mono text-xs">{tool.function_name}</div>
                      </td>
                      <td className="p-4">
                        <div className="font-medium text-text-secondary">{tool.display_name}</div>
                      </td>
                      <td className="p-4">
                        {tool.is_active ? (
                           <span className="text-xs text-emerald-400 bg-emerald-400/10 px-2 py-0.5 rounded-full border border-emerald-400/20">Active</span>
                        ) : (
                           <span className="text-xs text-text-muted bg-white/5 px-2 py-0.5 rounded-full border border-white/10">Disabled</span>
                        )}
                      </td>
                    </tr>
                  ))}
                  {tools.length === 0 && (
                    <tr>
                      <td colSpan="3" className="p-8 text-center text-text-muted">No tools registered. Click Sync to discover.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
