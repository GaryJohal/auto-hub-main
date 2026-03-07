import { useState, useEffect } from 'react';
import { Database, TrendingUp, Users, AlertCircle, LayoutDashboard, Plug, Settings2 } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';

import ClientListTab from './components/ClientListTab';
import IntegrationsTab from './components/IntegrationsTab';
import MetricsTab from './components/MetricsTab';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function ClientAnalyzerPage() {
  const [activeTab, setActiveTab] = useState('clients');
  
  // Data Sources State
  const [connectedSources, setConnectedSources] = useState([]);
  const [definitions, setDefinitions] = useState([]);

  useEffect(() => {
    if (activeTab === 'data-sources') {
      fetchDataSources();
      fetchDefinitions();
    }
  }, [activeTab]);

  const fetchDataSources = async () => {
    try {
      const res = await analyzerClient.get('/api/proxy/data-sources');
      setConnectedSources(res.data);
    } catch (err) {
      console.error("Failed to fetch connected sources:", err);
    }
  };

  const fetchDefinitions = async () => {
    try {
      const res = await analyzerClient.get('/api/proxy/data-sources/definitions');
      setDefinitions(res.data);
    } catch (err) {
      console.error("Failed to fetch definitions:", err);
    }
  };

  return (
    <div className="p-8 pb-20">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8 border-b border-glass-border pb-6">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-indigo-500/20 text-indigo-400 flex items-center justify-center">
              <Database size={20} />
            </div>
            <h1 className="text-3xl font-bold tracking-tight text-text-primary">Client Analyzer</h1>
          </div>
          <p className="text-text-secondary text-base mt-2">AI-driven analysis of client tickets, satisfaction scores, and service metrics.</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-4 mb-8 border-b border-glass-border pb-[1px]">
        {[
          { id: 'clients', label: 'Client List', icon: Users },
          { id: 'metrics', label: 'Metrics & Tools', icon: Settings2 },
          { id: 'data-sources', label: 'Integrations', icon: Plug }
        ].map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-5 py-2.5 rounded-t-lg font-medium transition-colors border-b-2 -mb-[2px] ${
              activeTab === tab.id 
                ? 'text-brand border-brand bg-brand/5' 
                : 'text-text-secondary border-transparent hover:text-text-primary hover:bg-white/5'
            }`}
          >
            <tab.icon size={16} />
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'clients' && <ClientListTab />}
      
      {activeTab === 'metrics' && <MetricsTab />}

      {activeTab === 'data-sources' && (
        <IntegrationsTab 
          connectedSources={connectedSources}
          definitions={definitions}
        />
      )}

    </div>
  );
}
