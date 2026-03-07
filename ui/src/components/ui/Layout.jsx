import { Outlet, useLocation, Link } from 'react-router-dom';
import { useAuth } from '@/contexts/AuthContext';
import { LayoutDashboard, LogOut, Settings, TerminalSquare, Sun, Moon } from 'lucide-react';
import { useTheme } from '@/app/ThemeProvider';

export default function Layout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const { theme, toggleTheme } = useTheme();

  const navItems = [
    { label: 'Apps Dashboard', path: '/', icon: LayoutDashboard },
    { label: 'Settings', path: '/settings', icon: Settings }
  ];

  return (
    <div className="flex h-screen w-screen overflow-hidden p-4 gap-4 bg-background transition-colors duration-300">
      
      {/* Sidebar - Re-written using Tailwind CSS for consistent theming */}
      <aside className="glass-panel w-72 flex flex-col p-6">
        <div className="mb-10 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-gradient-to-r from-brand to-brand-secondary shadow-glow animate-pulse"></div>
            <h2 className="text-xl font-bold tracking-tight bg-clip-text text-transparent bg-gradient-to-r from-text-primary to-text-muted">
              Auto Hub
            </h2>
          </div>
          <button 
            onClick={toggleTheme} 
            className="p-2 rounded-full hover:bg-glass-bg border border-transparent hover:border-glass-border transition-colors text-text-secondary hover:text-text-primary"
            aria-label="Toggle Theme"
          >
            {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </div>

        <nav className="flex flex-col gap-2 flex-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname === item.path;
            
            return (
              <Link 
                key={item.path} 
                to={item.path} 
                className={`flex items-center gap-3 px-4 py-3 rounded-md font-medium transition-all duration-200
                  ${isActive 
                    ? 'bg-brand/15 text-brand border-l-4 border-brand' 
                    : 'text-text-secondary hover:bg-white/5 hover:text-text-primary hover:-translate-y-0.5'
                  }`}
              >
                <Icon size={20} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="mt-auto flex flex-col gap-4 border-t border-glass-border pt-6">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-background-tertiary border border-glass-border flex items-center justify-center font-bold text-brand">
              {user?.displayName?.charAt(0) || 'U'}
            </div>
            <div className="flex flex-col">
              <span className="font-medium text-sm">{user?.displayName || 'User'}</span>
            </div>
          </div>
          <button className="btn btn-glass w-full justify-start" onClick={logout}>
            <LogOut size={16} /> Logout
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col gap-4 overflow-hidden">
        <header className="glass-panel h-16 flex items-center px-6 font-semibold text-text-secondary">
          <div className="breadcrumb">
            {navItems.find(n => n.path === location.pathname)?.label || 'Overview'}
          </div>
        </header>
        
        <div className="flex-1 overflow-y-auto rounded-xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
