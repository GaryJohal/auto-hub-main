import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Play, BarChart2 } from 'lucide-react';

export default function ClientReportPage() {
  const { clientId } = useParams();
  const navigate = useNavigate();

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="flex items-center gap-4 mb-8">
        <button 
          onClick={() => navigate('/agents/agent-client-analyzer')}
          className="w-10 h-10 rounded-lg bg-background-tertiary flex items-center justify-center text-text-secondary hover:text-text-primary hover:bg-white/10 transition-colors"
        >
          <ArrowLeft size={20} />
        </button>
        <div>
          <h1 className="text-3xl font-bold text-text-primary flex items-center gap-3">
            Client Report Analysis
          </h1>
          <p className="text-text-secondary mt-1">Run complex analytics loops and generate comprehensive reports for Client ID: {clientId}</p>
        </div>
      </div>

      <div className="glass-panel p-8">
         <div className="flex justify-between items-center mb-6 pb-6 border-b border-glass-border">
            <h2 className="text-xl font-semibold flex items-center gap-2">
                <BarChart2 className="text-brand" size={24} /> 
                Report Engine Summary
            </h2>
            <button className="btn btn-primary px-6 py-2.5 shadow-md">
                <Play size={18} /> Refresh Report Run
            </button>
         </div>

         <div className="py-20 flex flex-col items-center justify-center text-text-muted">
            <p className="text-lg">Report viewing engine not yet implemented.</p>
            <p className="text-sm mt-2">Latest SQL report parameters will be displayed here.</p>
         </div>
      </div>
    </div>
  );
}
