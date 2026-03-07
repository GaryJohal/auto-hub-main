import { useEffect } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '@/contexts/AuthContext';
import { useTheme } from '@/app/ThemeProvider';
import { ShieldCheck, Sun, Moon } from 'lucide-react';


export default function Login() {
  const { user, loading } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();

  if (loading) return null;
  
  if (user) {
    const from = location.state?.from?.pathname || '/';
    return <Navigate to={from} replace />;
  }

  const handleMicrosoftLogin = () => {
    window.location.href = '/api/auth/microsoft';
  };

  return (
    <div className="min-h-screen w-full flex items-center justify-center p-6 animated-bg">
      <div className="absolute top-6 right-6 z-50">
        <button 
          onClick={toggleTheme} 
          className="p-3 rounded-full glass-panel hover:bg-white/10 transition-colors text-text-secondary hover:text-text-primary"
          aria-label="Toggle Theme"
        >
          {theme === 'dark' ? <Sun size={20} /> : <Moon size={20} />}
        </button>
      </div>
      
      <div className="glass-panel w-full max-w-md p-10 flex flex-col gap-10 text-center relative overflow-hidden group">
        
        {/* Subtle top edge highlight */}
        <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-white/40 to-transparent"></div>

        <div className="flex flex-col items-center gap-4">
          <div className="w-16 h-16 rounded-full bg-gradient-to-br from-brand to-brand-secondary shadow-glow animate-pulse"></div>
          <h1 className="text-3xl font-bold tracking-tight">Automation Hub</h1>
          <p className="text-text-secondary leading-relaxed">
            Login to securely access internal agent microservices.
          </p>
        </div>

        <div className="flex flex-col gap-4 w-full">
          <button className="btn btn-primary w-full py-3.5 text-base" onClick={handleMicrosoftLogin}>
            <ShieldCheck size={20} />
            Continue with Microsoft 365
          </button>
        </div>
        
        <div className="mt-4 text-xs text-text-muted uppercase tracking-wider font-semibold">
          Centralized RBAC Identity Gateway
        </div>
      </div>
    </div>
  );
}
