import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/contexts/AuthContext';

const MODES = [
  { value: 'overview',         label: 'Overview',         dot: 'bg-white/40',  path: '/agents/agent-digital-qa' },
  { value: 'ticket-qa',        label: 'Ticket QA',        dot: 'bg-brand',     path: '/agents/agent-digital-qa/ticket-qa' },
  { value: 'service-call-qa',  label: 'Service Call QA',  dot: 'bg-green-400', path: '/agents/agent-digital-qa/service-call-qa' },
  { value: 'live-qa',          label: 'Live QA',          dot: 'bg-red-400',   path: '/agents/agent-digital-qa/live-qa' },
];

/**
 * Shared header for all QA pages.
 * Props:
 *   activeMode — 'overview' | 'ticket-qa' | 'service-call-qa'
 *   actions    — optional JSX rendered between the mode dropdown and settings gear
 */
export default function QAHeader({ activeMode, actions }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [modeOpen, setModeOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const modeRef = useRef(null);
  const settingsRef = useRef(null);

  useEffect(() => {
    function handle(e) {
      if (modeRef.current && !modeRef.current.contains(e.target)) setModeOpen(false);
      if (settingsRef.current && !settingsRef.current.contains(e.target)) setSettingsOpen(false);
    }
    document.addEventListener('mousedown', handle);
    return () => document.removeEventListener('mousedown', handle);
  }, []);

  const current = MODES.find(m => m.value === activeMode) || MODES[0];

  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
      <div className="flex items-center gap-3">
        <div>
          <h1 className="text-4xl font-black tracking-tight text-text-primary">Digital QA</h1>
          <p className="text-text-secondary mt-1">Quality assurance dashboard</p>
        </div>

        {/* Mode dropdown */}
        <div className="relative ml-2" ref={modeRef}>
          <button
            onClick={() => setModeOpen(p => !p)}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg glass-panel text-sm font-semibold text-text-primary transition-colors border border-white/10"
          >
            <span className={`inline-block w-2 h-2 rounded-full ${current.dot}`} />
            {current.label}
            <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" className={`transition-transform ${modeOpen ? 'rotate-180' : ''}`}>
              <polyline points="6 9 12 15 18 9" />
            </svg>
          </button>

          {modeOpen && (
            <div className="absolute left-0 mt-2 w-48 glass-panel rounded-xl border border-white/10 shadow-xl z-50 py-1 overflow-hidden">
              {MODES.map(opt => (
                <button
                  key={opt.value}
                  onClick={() => { navigate(opt.path); setModeOpen(false); }}
                  className={`w-full text-left px-4 py-2.5 text-sm flex items-center gap-2 transition-colors ${
                    activeMode === opt.value
                      ? 'text-text-primary bg-white/8'
                      : 'text-text-secondary hover:text-text-primary hover:bg-white/5'
                  }`}
                >
                  <span className={`inline-block w-2 h-2 rounded-full ${opt.dot}`} />
                  {opt.label}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Back button — shown only when a sub-mode is active */}
        {(activeMode === 'ticket-qa' || activeMode === 'service-call-qa' || activeMode === 'live-qa') && (
          <button
            onClick={() => navigate('/agents/agent-digital-qa')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors border border-white/10"
            aria-label="Back to overview"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="15 18 9 12 15 6" />
            </svg>
            Back
          </button>
        )}
      </div>

      <div className="flex items-center gap-3">
        {actions}

        {/* Settings gear */}
        <div className="relative" ref={settingsRef}>
          <button
            onClick={() => setSettingsOpen(p => !p)}
            className="p-2 rounded-lg glass-panel text-text-secondary hover:text-text-primary transition-colors"
            aria-label="Settings"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
            </svg>
          </button>

          {settingsOpen && (
            <div className="absolute right-0 mt-2 w-52 glass-panel rounded-xl border border-white/10 shadow-xl z-50 py-1 overflow-hidden">
              {user?.isSuperadmin ? (
                <>
                  <button
                    onClick={() => { setSettingsOpen(false); navigate('/agents/agent-digital-qa/settings'); }}
                    className="w-full text-left px-4 py-2.5 text-sm text-text-secondary hover:text-text-primary hover:bg-white/5 transition-colors flex items-center gap-2"
                  >
                    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 01-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z" /></svg>
                    All Settings
                  </button>
                  <button
                    onClick={() => { setSettingsOpen(false); navigate('/agents/agent-digital-qa/settings/parameters'); }}
                    className="w-full text-left px-4 py-2.5 text-sm text-text-secondary hover:text-text-primary hover:bg-white/5 transition-colors"
                  >
                    Edit Parameters
                  </button>
                </>
              ) : (
                <p className="px-4 py-2.5 text-sm text-text-secondary/50 select-none">No settings available</p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
