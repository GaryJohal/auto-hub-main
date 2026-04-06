import { useState, useRef, useEffect, useCallback } from 'react';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

/**
 * QA Chat Panel — a compact chat bubble/popup assistant (like ElevenLabs style).
 * Uses GPT-4.1-mini with live QA data context injected server-side.
 * Has compact and expanded modes.
 */
export default function QAChatPanel({ isOpen, onClose }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const scrollRef = useRef(null);
  const inputRef = useRef(null);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading]);

  // Focus input when panel opens
  useEffect(() => {
    if (isOpen && inputRef.current) {
      setTimeout(() => inputRef.current?.focus(), 200);
    }
  }, [isOpen]);

  const sendMessage = useCallback(async () => {
    const text = input.trim();
    if (!text || loading) return;

    const userMsg = { role: 'user', content: text };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const res = await qaClient.post('/qa-chat', {
        messages: messages.map(m => ({ role: m.role, content: m.content })),
        message: text,
      });
      setMessages(prev => [...prev, { role: 'assistant', content: res.data.content }]);
    } catch (err) {
      console.error('Chat error:', err);
      setMessages(prev => [
        ...prev,
        { role: 'assistant', content: 'I was unable to process that request. Please try again.' },
      ]);
    } finally {
      setLoading(false);
    }
  }, [input, loading, messages]);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const clearChat = () => {
    setMessages([]);
  };

  const SUGGESTIONS = [
    'Critical tickets?',
    'Technician flags?',
    'SLA breaches?',
  ];

  if (!isOpen) return null;

  // Compact popup dimensions vs expanded
  const popupWidth = isExpanded ? 'w-[500px]' : 'w-[360px]';
  const popupHeight = isExpanded ? 'h-[600px]' : 'h-[480px]';

  return (
    <>
      {/* Chat Popup - positioned at bottom right like a chat bubble */}
      <div 
        className={`fixed bottom-24 right-6 z-50 ${popupWidth} ${popupHeight} flex flex-col bg-[#0f1117] border border-white/10 rounded-2xl shadow-2xl shadow-black/50 animate-popup-in overflow-hidden transition-all duration-200`}
      >
        {/* Header - Compact */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-white/10 bg-[#0f1117]/80 backdrop-blur-sm shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-brand/20 flex items-center justify-center">
              <svg className="w-3.5 h-3.5 text-brand" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
              </svg>
            </div>
            <div>
              <h2 className="text-xs font-bold text-text-primary leading-tight">QA Assistant</h2>
              <p className="text-[9px] text-text-secondary leading-tight">Live QA data</p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            {messages.length > 0 && (
              <button
                onClick={clearChat}
                className="px-2 py-1 rounded-md text-[9px] font-semibold text-text-secondary hover:text-text-primary hover:bg-white/5 transition-colors"
                title="Clear conversation"
              >
                Clear
              </button>
            )}
            {/* Expand/Collapse button */}
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="p-1.5 rounded-md text-text-secondary hover:text-text-primary hover:bg-white/10 transition-colors"
              aria-label={isExpanded ? 'Collapse chat' : 'Expand chat'}
              title={isExpanded ? 'Collapse' : 'Expand'}
            >
              {isExpanded ? (
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 9V4.5M9 9H4.5M9 9L3.75 3.75M9 15v4.5M9 15H4.5M9 15l-5.25 5.25M15 9h4.5M15 9V4.5M15 9l5.25-5.25M15 15h4.5M15 15v4.5m0-4.5l5.25 5.25" />
                </svg>
              ) : (
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 3.75v4.5m0-4.5h4.5m-4.5 0L9 9M3.75 20.25v-4.5m0 4.5h4.5m-4.5 0L9 15M20.25 3.75h-4.5m4.5 0v4.5m0-4.5L15 9m5.25 11.25h-4.5m4.5 0v-4.5m0 4.5L15 15" />
                </svg>
              )}
            </button>
            {/* Close button */}
            <button
              onClick={onClose}
              className="p-1.5 rounded-md text-text-secondary hover:text-text-primary hover:bg-white/10 transition-colors"
              aria-label="Close chat"
            >
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>

        {/* Messages - Scrollable area */}
        <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
          {messages.length === 0 && !loading && (
            <div className="flex flex-col items-center justify-center h-full text-center py-6">
              <div className="w-10 h-10 rounded-xl bg-brand/10 flex items-center justify-center mb-3">
                <svg className="w-5 h-5 text-brand" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 00-2.455 2.456z" />
                </svg>
              </div>
              <h3 className="text-xs font-bold text-text-primary mb-1">How can I help?</h3>
              <p className="text-[10px] text-text-secondary mb-4 max-w-[200px]">
                Ask about tickets, flags, SLA status, and more
              </p>
              <div className="flex flex-wrap gap-1.5 justify-center">
                {SUGGESTIONS.map((s, i) => (
                  <button
                    key={i}
                    onClick={() => { setInput(s); setTimeout(() => inputRef.current?.focus(), 50); }}
                    className="px-2.5 py-1.5 rounded-lg bg-white/[0.03] border border-white/5 text-[10px] text-text-secondary hover:text-text-primary hover:bg-white/[0.06] hover:border-white/10 transition-all"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg, i) => (
            <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[85%] ${msg.role === 'user' ? 'order-2' : ''}`}>
                {msg.role === 'assistant' && (
                  <div className="flex items-center gap-1 mb-0.5">
                    <div className="w-4 h-4 rounded bg-brand/20 flex items-center justify-center">
                      <svg className="w-2.5 h-2.5 text-brand" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
                      </svg>
                    </div>
                    <span className="text-[9px] text-text-secondary font-semibold">QA Assistant</span>
                  </div>
                )}
                <div className={`px-3 py-2 rounded-xl text-xs leading-relaxed ${
                  msg.role === 'user'
                    ? 'bg-brand/20 text-text-primary rounded-tr-sm'
                    : 'bg-white/[0.04] text-text-primary border border-white/5 rounded-tl-sm'
                }`}>
                  <MessageContent content={msg.content} />
                </div>
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="max-w-[85%]">
                <div className="flex items-center gap-1 mb-0.5">
                  <div className="w-4 h-4 rounded bg-brand/20 flex items-center justify-center">
                    <svg className="w-2.5 h-2.5 text-brand" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
                    </svg>
                  </div>
                  <span className="text-[9px] text-text-secondary font-semibold">QA Assistant</span>
                </div>
                <div className="px-3 py-2 rounded-xl bg-white/[0.04] border border-white/5 rounded-tl-sm">
                  <div className="flex items-center gap-1">
                    <span className="w-1 h-1 bg-text-secondary/50 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                    <span className="w-1 h-1 bg-text-secondary/50 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                    <span className="w-1 h-1 bg-text-secondary/50 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Input area - Compact */}
        <div className="px-3 py-3 border-t border-white/10 bg-[#0f1117]/80 backdrop-blur-sm shrink-0">
          <div className="flex items-end gap-2">
            <textarea
              ref={inputRef}
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about QA data..."
              rows={1}
              className="flex-1 resize-none bg-white/[0.04] border border-white/10 rounded-xl px-3 py-2.5 text-xs text-text-primary placeholder-text-secondary/50 focus:outline-none focus:border-brand/50 focus:ring-1 focus:ring-brand/20 transition-all"
              style={{ maxHeight: '80px', minHeight: '38px' }}
              onInput={e => {
                e.target.style.height = 'auto';
                e.target.style.height = Math.min(e.target.scrollHeight, 80) + 'px';
              }}
            />
            <button
              onClick={sendMessage}
              disabled={!input.trim() || loading}
              className="p-2.5 rounded-xl bg-brand hover:bg-brand/80 text-white transition-colors disabled:opacity-30 disabled:cursor-not-allowed shrink-0"
              aria-label="Send message"
            >
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 12L3.269 3.126A59.768 59.768 0 0121.485 12 59.77 59.77 0 013.27 20.876L5.999 12zm0 0h7.5" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <style>{`
        @keyframes popup-in {
          from { 
            opacity: 0;
            transform: translateY(20px) scale(0.95);
          }
          to { 
            opacity: 1;
            transform: translateY(0) scale(1);
          }
        }
        .animate-popup-in { animation: popup-in 0.2s ease-out; }
      `}</style>
    </>
  );
}


/* ── Markdown-lite renderer for assistant messages ───────────────── */
function MessageContent({ content }) {
  if (!content) return null;

  // Split by double newlines for paragraphs
  const paragraphs = content.split(/\n\n+/);

  return (
    <div className="space-y-2">
      {paragraphs.map((para, pi) => {
        // Check if this paragraph is a bullet list
        const lines = para.split('\n');
        const isList = lines.every(l => /^\s*[-*]\s/.test(l) || l.trim() === '');

        if (isList) {
          return (
            <ul key={pi} className="space-y-1 ml-1">
              {lines.filter(l => l.trim()).map((line, li) => (
                <li key={li} className="flex items-start gap-2 text-sm">
                  <span className="w-1 h-1 rounded-full bg-text-secondary/50 mt-2 shrink-0" />
                  <span>{formatInlineText(line.replace(/^\s*[-*]\s+/, ''))}</span>
                </li>
              ))}
            </ul>
          );
        }

        // Check for numbered list
        const isNumbered = lines.every(l => /^\s*\d+[.)]\s/.test(l) || l.trim() === '');
        if (isNumbered) {
          return (
            <ol key={pi} className="space-y-1 ml-1">
              {lines.filter(l => l.trim()).map((line, li) => (
                <li key={li} className="flex items-start gap-2 text-sm">
                  <span className="text-text-secondary/60 font-mono text-xs mt-0.5 shrink-0">{li + 1}.</span>
                  <span>{formatInlineText(line.replace(/^\s*\d+[.)]\s+/, ''))}</span>
                </li>
              ))}
            </ol>
          );
        }

        // Regular paragraph — handle single newlines within it
        return (
          <p key={pi} className="text-sm leading-relaxed">
            {lines.map((line, li) => (
              <span key={li}>
                {li > 0 && <br />}
                {formatInlineText(line)}
              </span>
            ))}
          </p>
        );
      })}
    </div>
  );
}

function formatInlineText(text) {
  // Bold: **text** or __text__
  const parts = text.split(/(\*\*[^*]+\*\*|__[^_]+__)/g);
  return parts.map((part, i) => {
    if (/^\*\*.*\*\*$/.test(part) || /^__.*__$/.test(part)) {
      return <strong key={i} className="font-bold text-text-primary">{part.slice(2, -2)}</strong>;
    }
    // Ticket reference: #123456
    const ticketParts = part.split(/(#\d{4,})/g);
    if (ticketParts.length > 1) {
      return ticketParts.map((tp, ti) => {
        if (/^#\d{4,}$/.test(tp)) {
          return <span key={`${i}-${ti}`} className="font-mono text-brand font-semibold">{tp}</span>;
        }
        return tp;
      });
    }
    return part;
  });
}
