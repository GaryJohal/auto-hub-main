import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Settings, Database } from 'lucide-react';

export default function ClientDetailPage() {
  const { clientId } = useParams();
  const navigate = useNavigate();

  return (
    <div className="p-8 max-w-5xl mx-auto">
      <div className="flex items-center gap-4 mb-8">
        <button 
          onClick={() => navigate('/agents/agent-client-analyzer')}
          className="w-10 h-10 rounded-lg bg-background-tertiary flex items-center justify-center text-text-secondary hover:text-text-primary hover:bg-white/10 transition-colors"
        >
          <ArrowLeft size={20} />
        </button>
        <div>
          <h1 className="text-3xl font-bold text-text-primary flex items-center gap-3">
            Client Configuration
          </h1>
          <p className="text-text-secondary mt-1">Configure metrics and thresholds for Client ID: {clientId}</p>
        </div>
      </div>

      <div className="glass-panel p-12 flex flex-col items-center justify-center text-text-muted gap-4">
        <Settings size={48} className="opacity-50" />
        <p className="text-lg font-medium text-text-primary">Configuration Module Scaffolded</p>
        <p className="max-w-md text-center">In future iterations, you will configure data source mappings and calculation thresholds for specific analysis metrics here.</p>
      </div>
    </div>
  );
}
