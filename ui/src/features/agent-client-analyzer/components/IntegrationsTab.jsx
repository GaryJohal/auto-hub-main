import { Database, CheckCircle2, ChevronRight } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export default function IntegrationsTab({
  connectedSources,
  definitions
}) {
  const navigate = useNavigate();
  
  // For demo, we explicitly show top tools
  const availableTools = [
    { name: 'Halo PSA', id: 'halo-psa', icon: 'https://usehalo.com/wp-content/uploads/2024/05/HaloPSA_RZ_SVG.svg' },
    { name: 'ConnectWise Manage', id: 'connectwise', icon: 'https://www.connectwise.com/globalassets/media/logos/company-logos/connectwise-horiz-master.png' },
    { name: 'SharePoint', id: 'sharepoint', icon: 'https://res-1.cdn.office.net/files/fabric-cdn-prod_20251008.001/assets/brand-icons/product/svg/sharepoint_48x1.svg' },
    { name: 'N-able N-central', id: 'nable', icon: null }
  ];

  return (
    <div className="animate-in fade-in slide-in-from-bottom-2 duration-300">
      <div className="flex flex-col gap-8">
        <div>
          <h2 className="text-xl font-semibold text-text-primary mb-6">Available Integrations</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {availableTools.map(tool => (
              <div 
                key={tool.id} 
                onClick={() => navigate(`/agents/agent-client-analyzer/${tool.id}`)}
                className="glass-panel relative overflow-hidden p-6 flex flex-col items-center justify-center gap-4 cursor-pointer group hover:border-brand/60 hover:-translate-y-1 transition-all duration-300"
                title={`Configure ${tool.name}`}
              >
                {/* Subtle gradient hover background */}
                <div className="absolute inset-0 bg-gradient-to-br from-brand/0 to-brand/5 opacity-0 group-hover:opacity-100 transition-opacity duration-300 rounded-xl pointer-events-none" />
                
                <div className="w-16 h-16 rounded-xl bg-white flex items-center justify-center border border-black/5 dark:border-white/10 shadow-sm group-hover:scale-105 group-hover:shadow-glow transition-all duration-300 overflow-hidden p-2">
                  {tool.icon ? (
                    <img src={tool.icon} alt={tool.name} className="w-full h-full object-contain" />
                  ) : (
                    <Database size={28} className="text-text-secondary" />
                  )}
                </div>
                
                <div className="flex flex-col items-center gap-1 z-10">
                  <span className="font-semibold text-text-primary text-center leading-snug">{tool.name}</span>
                  <span className="text-xs font-medium text-text-secondary flex items-center gap-1 group-hover:text-brand transition-colors duration-300">
                    Configure Integration <ChevronRight size={14} className="group-hover:translate-x-0.5 transition-transform" />
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div>
          <h2 className="text-xl font-semibold text-text-primary mb-6">Connected Sources</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
            {connectedSources.length === 0 ? (
              <div className="col-span-full flex flex-col items-center justify-center p-12 glass-panel text-text-muted border-dashed border-2">
                <Database size={48} className="mb-4 opacity-50 text-text-secondary" />
                <p>No Data Sources Connected Yet.</p>
              </div>
            ) : (
              connectedSources.map((source) => (
                <div key={source.id} className="glass-panel p-6 flex flex-col gap-4">
                  <div className="flex justify-between items-start">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-md bg-white/5 border border-white/10 flex items-center justify-center overflow-hidden">
                        {source.logo_url ? (
                          <img src={source.logo_url} alt={source.display_name} className="w-6 h-6 object-contain" />
                        ) : (
                          <Database size={20} className="text-text-secondary" />
                        )}
                      </div>
                      <div>
                        <h3 className="font-semibold text-text-primary">{source.display_name}</h3>
                        <p className="text-xs text-text-secondary uppercase tracking-wider">{source.auth_type}</p>
                      </div>
                    </div>
                    {source.status === 'active' && (
                      <span className="flex items-center gap-1 text-xs text-emerald-400 bg-emerald-400/10 px-2 py-1 rounded-full border border-emerald-400/20">
                        <CheckCircle2 size={12} /> Active
                      </span>
                    )}
                  </div>
                  <div className="mt-auto pt-4 border-t border-glass-border">
                    <span className="text-xs text-text-muted">Last Updated: {new Date(source.updated_at).toLocaleString()}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
