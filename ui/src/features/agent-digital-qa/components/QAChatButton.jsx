import { useState } from 'react';
import QAChatPanel from './QAChatPanel';

/**
 * Floating QA Chat button + slide-out panel.
 * Render this once at the QA routes layout level so it appears on all pages.
 */
export default function QAChatButton() {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <>
      {/* Floating action button */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="fixed bottom-6 right-6 z-30 w-14 h-14 rounded-2xl bg-brand shadow-lg shadow-brand/25 hover:shadow-brand/40 text-white flex items-center justify-center transition-all hover:scale-105 active:scale-95 group"
          aria-label="Open QA Assistant"
        >
          <svg className="w-6 h-6 group-hover:scale-110 transition-transform" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M8.625 12a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H8.25m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H12m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0h-.375M21 12c0 4.556-4.03 8.25-9 8.25a9.764 9.764 0 01-2.555-.337A5.972 5.972 0 015.41 20.97a5.969 5.969 0 01-.474-.065 4.48 4.48 0 00.978-2.025c.09-.457-.133-.901-.467-1.226C3.93 16.178 3 14.189 3 12c0-4.556 4.03-8.25 9-8.25s9 3.694 9 8.25z" />
          </svg>
          {/* Tooltip */}
          <span className="absolute right-full mr-3 px-3 py-1.5 rounded-lg bg-[#1a1d27] text-text-primary text-xs font-semibold whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none border border-white/10 shadow-lg">
            QA Assistant
          </span>
        </button>
      )}

      {/* Chat panel */}
      <QAChatPanel isOpen={isOpen} onClose={() => setIsOpen(false)} />
    </>
  );
}
