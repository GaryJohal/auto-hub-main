import { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

/**
 * QA Chat Panel — Expert MSP QA Assistant
 * Features:
 * - Typing effect for responses
 * - Rich markdown rendering (tables, headers, lists, code)
 * - Auto-scroll on new content
 * - Expanded/compact modes
 */
export default function QAChatPanel({ isOpen, onClose }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const [typingMessage, setTypingMessage] = useState(null); // For typing effect
  const scrollRef = useRef(null);
  const inputRef = useRef(null);
  const typingRef = useRef(null);

  // Auto-scroll to bottom on new messages or typing
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading, typingMessage]);

  // Focus input when panel opens
  useEffect(() => {
    if (isOpen && inputRef.current) {
      setTimeout(() => inputRef.current?.focus(), 200);
    }
  }, [isOpen]);

  // Cleanup typing animation on unmount
  useEffect(() => {
    return () => {
      if (typingRef.current) clearInterval(typingRef.current);
    };
  }, []);

  // Typing effect function
  const typeMessage = useCallback((fullText, onComplete) => {
    if (typingRef.current) clearInterval(typingRef.current);
    
    let index = 0;
    const chunkSize = 3; // Characters per tick
    const speed = 15; // ms per tick
    
    setTypingMessage('');
    
    typingRef.current = setInterval(() => {
      if (index < fullText.length) {
        const nextIndex = Math.min(index + chunkSize, fullText.length);
        setTypingMessage(fullText.slice(0, nextIndex));
        index = nextIndex;
      } else {
        clearInterval(typingRef.current);
        typingRef.current = null;
        setTypingMessage(null);
        onComplete(fullText);
      }
    }, speed);
  }, []);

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
      
      setLoading(false);
      
      // Start typing effect
      typeMessage(res.data.content, (fullText) => {
        setMessages(prev => [...prev, { role: 'assistant', content: fullText }]);
      });
      
    } catch (err) {
      console.error('Chat error:', err);
      setLoading(false);
      setMessages(prev => [
        ...prev,
        { role: 'assistant', content: '⚠️ I encountered an error processing your request. Please try again.' },
      ]);
    }
  }, [input, loading, messages, typeMessage]);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const clearChat = () => {
    setMessages([]);
    setTypingMessage(null);
    if (typingRef.current) clearInterval(typingRef.current);
  };

  // Skip typing animation
  const skipTyping = () => {
    if (typingRef.current && typingMessage) {
      clearInterval(typingRef.current);
      typingRef.current = null;
      // We need to get the full message - store it in a ref
    }
  };

  const SUGGESTIONS = [
    'QA score of last 30 days?',
    'List low performers',
    'What are improvement areas?',
    'Show critical tickets',
    'Engineer performance summary',
  ];

  if (!isOpen) return null;

  // Compact popup dimensions vs expanded
  const popupWidth = isExpanded ? 'w-[600px]' : 'w-[420px]';
  const popupHeight = isExpanded ? 'h-[700px]' : 'h-[540px]';

  return (
    <>
      <div 
        className={`fixed bottom-24 right-6 z-50 ${popupWidth} ${popupHeight} flex flex-col bg-[#0f1117] border border-white/10 rounded-2xl shadow-2xl shadow-black/50 animate-popup-in overflow-hidden transition-all duration-200`}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-white/10 bg-gradient-to-r from-[#0f1117] to-purple-900/10 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-purple-500/30 to-blue-500/30 flex items-center justify-center ring-1 ring-purple-500/20">
              <svg className="w-4 h-4 text-purple-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
              </svg>
            </div>
            <div>
              <h2 className="text-sm font-bold text-text-primary leading-tight">QA Analyst</h2>
              <p className="text-[10px] text-text-secondary leading-tight">MSP Quality Intelligence</p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            {messages.length > 0 && (
              <button
                onClick={clearChat}
                className="px-2.5 py-1 rounded-md text-[10px] font-semibold text-text-secondary hover:text-text-primary hover:bg-white/5 transition-colors"
                title="Clear conversation"
              >
                Clear
              </button>
            )}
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

        {/* Messages */}
        <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-4 space-y-4 scroll-smooth">
          {/* Welcome state */}
          {messages.length === 0 && !loading && !typingMessage && (
            <div className="flex flex-col items-center justify-center h-full text-center py-6">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-purple-500/20 to-blue-500/20 flex items-center justify-center mb-4 ring-1 ring-purple-500/20">
                <svg className="w-7 h-7 text-purple-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 00-2.455 2.456z" />
                </svg>
              </div>
              <h3 className="text-sm font-bold text-text-primary mb-1">QA Analyst at your service</h3>
              <p className="text-xs text-text-secondary mb-5 max-w-[280px]">
                Ask me about QA scores, engineer performance, improvement areas, and more
              </p>
              <div className="flex flex-wrap gap-2 justify-center max-w-[360px]">
                {SUGGESTIONS.map((s, i) => (
                  <button
                    key={i}
                    onClick={() => { setInput(s); setTimeout(() => inputRef.current?.focus(), 50); }}
                    className="px-3 py-2 rounded-xl bg-white/[0.03] border border-white/5 text-[11px] text-text-secondary hover:text-text-primary hover:bg-white/[0.06] hover:border-purple-500/20 transition-all"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Message history */}
          {messages.map((msg, i) => (
            <ChatMessage key={i} message={msg} />
          ))}

          {/* Typing indicator (while waiting for response) */}
          {loading && (
            <div className="flex justify-start">
              <div className="max-w-[90%]">
                <MessageHeader />
                <div className="px-4 py-3 rounded-2xl bg-white/[0.03] border border-white/5 rounded-tl-sm">
                  <div className="flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 bg-purple-400/60 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                    <span className="w-1.5 h-1.5 bg-purple-400/60 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                    <span className="w-1.5 h-1.5 bg-purple-400/60 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                    <span className="ml-2 text-[10px] text-text-secondary">Analyzing data...</span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Typing effect message */}
          {typingMessage !== null && (
            <div className="flex justify-start">
              <div className="max-w-[90%]">
                <MessageHeader />
                <div className="px-4 py-3 rounded-2xl bg-white/[0.03] border border-white/5 rounded-tl-sm">
                  <MessageContent content={typingMessage} />
                  <span className="inline-block w-0.5 h-4 bg-purple-400 ml-0.5 animate-pulse" />
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Input area */}
        <div className="px-4 py-3 border-t border-white/10 bg-[#0f1117]/90 backdrop-blur-sm shrink-0">
          <div className="flex items-end gap-2">
            <textarea
              ref={inputRef}
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about QA scores, engineers, improvements..."
              rows={1}
              className="flex-1 resize-none bg-white/[0.04] border border-white/10 rounded-xl px-4 py-3 text-sm text-text-primary placeholder-text-secondary/50 focus:outline-none focus:border-purple-500/50 focus:ring-2 focus:ring-purple-500/10 transition-all"
              style={{ maxHeight: '100px', minHeight: '44px' }}
              onInput={e => {
                e.target.style.height = 'auto';
                e.target.style.height = Math.min(e.target.scrollHeight, 100) + 'px';
              }}
            />
            <button
              onClick={sendMessage}
              disabled={!input.trim() || loading || typingMessage !== null}
              className="p-3 rounded-xl bg-gradient-to-r from-purple-600 to-purple-500 hover:from-purple-500 hover:to-purple-400 text-white transition-all disabled:opacity-30 disabled:cursor-not-allowed shrink-0 shadow-lg shadow-purple-500/20"
              aria-label="Send message"
            >
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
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
        .animate-popup-in { animation: popup-in 0.25s ease-out; }
      `}</style>
    </>
  );
}


/* ── Chat Message Component ────────────────────────────────────────────────── */
function ChatMessage({ message }) {
  const isUser = message.role === 'user';
  
  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div className={`max-w-[90%] ${isUser ? 'order-2' : ''}`}>
        {!isUser && <MessageHeader />}
        <div className={`px-4 py-3 rounded-2xl text-sm leading-relaxed ${
          isUser
            ? 'bg-gradient-to-r from-purple-600/30 to-purple-500/20 text-text-primary rounded-tr-sm border border-purple-500/20'
            : 'bg-white/[0.03] text-text-primary border border-white/5 rounded-tl-sm'
        }`}>
          <MessageContent content={message.content} />
        </div>
      </div>
    </div>
  );
}

function MessageHeader() {
  return (
    <div className="flex items-center gap-1.5 mb-1.5">
      <div className="w-5 h-5 rounded-md bg-gradient-to-br from-purple-500/30 to-blue-500/30 flex items-center justify-center">
        <svg className="w-2.5 h-2.5 text-purple-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
        </svg>
      </div>
      <span className="text-[10px] text-purple-400/80 font-semibold">QA Analyst</span>
    </div>
  );
}


/* ── Enhanced Markdown Renderer ──────────────────────────────────────────────── */
function MessageContent({ content }) {
  if (!content) return null;

  // Parse content into blocks
  const blocks = useMemo(() => parseMarkdown(content), [content]);

  return (
    <div className="space-y-3 qa-chat-content">
      {blocks.map((block, i) => renderBlock(block, i))}
    </div>
  );
}

function parseMarkdown(text) {
  const blocks = [];
  const lines = text.split('\n');
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    
    // Table detection
    if (line.includes('|') && i + 1 < lines.length && lines[i + 1].includes('---')) {
      const tableLines = [];
      while (i < lines.length && lines[i].includes('|')) {
        tableLines.push(lines[i]);
        i++;
      }
      if (tableLines.length >= 2) {
        blocks.push({ type: 'table', lines: tableLines });
        continue;
      }
    }

    // Header detection (## or ###)
    if (/^#{1,4}\s/.test(line)) {
      const level = line.match(/^(#{1,4})/)[1].length;
      const text = line.replace(/^#{1,4}\s+/, '').replace(/\*\*/g, '');
      blocks.push({ type: 'header', level, text });
      i++;
      continue;
    }

    // Bold line (entire line is bold like **Something**)
    if (/^\*\*[^*]+\*\*$/.test(line.trim())) {
      blocks.push({ type: 'boldLine', text: line.trim().slice(2, -2) });
      i++;
      continue;
    }

    // Bullet list detection
    if (/^\s*[-*•]\s/.test(line)) {
      const listItems = [];
      while (i < lines.length && (/^\s*[-*•]\s/.test(lines[i]) || lines[i].trim() === '')) {
        if (lines[i].trim()) {
          listItems.push(lines[i].replace(/^\s*[-*•]\s+/, ''));
        }
        i++;
      }
      blocks.push({ type: 'bulletList', items: listItems });
      continue;
    }

    // Numbered list detection
    if (/^\s*\d+[.)]\s/.test(line)) {
      const listItems = [];
      while (i < lines.length && (/^\s*\d+[.)]\s/.test(lines[i]) || lines[i].trim() === '')) {
        if (lines[i].trim()) {
          listItems.push(lines[i].replace(/^\s*\d+[.)]\s+/, ''));
        }
        i++;
      }
      blocks.push({ type: 'numberedList', items: listItems });
      continue;
    }

    // Code block
    if (line.startsWith('```')) {
      const codeLines = [];
      i++;
      while (i < lines.length && !lines[i].startsWith('```')) {
        codeLines.push(lines[i]);
        i++;
      }
      blocks.push({ type: 'code', content: codeLines.join('\n') });
      i++;
      continue;
    }

    // Empty line
    if (!line.trim()) {
      i++;
      continue;
    }

    // Regular paragraph (collect consecutive non-special lines)
    const paragraphLines = [];
    while (i < lines.length && lines[i].trim() && 
           !lines[i].startsWith('#') && 
           !/^\s*[-*•]\s/.test(lines[i]) &&
           !/^\s*\d+[.)]\s/.test(lines[i]) &&
           !lines[i].includes('|') &&
           !lines[i].startsWith('```')) {
      paragraphLines.push(lines[i]);
      i++;
    }
    if (paragraphLines.length) {
      blocks.push({ type: 'paragraph', text: paragraphLines.join(' ') });
    }
  }

  return blocks;
}

function renderBlock(block, key) {
  switch (block.type) {
    case 'header':
      const HeaderTag = `h${Math.min(block.level + 2, 6)}`;
      const headerClasses = {
        1: 'text-base font-bold text-text-primary mt-2',
        2: 'text-sm font-bold text-text-primary mt-2',
        3: 'text-sm font-semibold text-text-primary mt-1.5',
        4: 'text-xs font-semibold text-text-secondary mt-1',
      };
      return (
        <div key={key} className={headerClasses[block.level] || headerClasses[2]}>
          {formatInlineText(block.text)}
        </div>
      );

    case 'boldLine':
      return (
        <div key={key} className="text-sm font-bold text-text-primary mt-1">
          {formatInlineText(block.text)}
        </div>
      );

    case 'table':
      return <MarkdownTable key={key} lines={block.lines} />;

    case 'bulletList':
      return (
        <ul key={key} className="space-y-1.5 ml-1">
          {block.items.map((item, i) => (
            <li key={i} className="flex items-start gap-2 text-sm">
              <span className="w-1.5 h-1.5 rounded-full bg-purple-400/60 mt-2 shrink-0" />
              <span className="text-text-primary/90">{formatInlineText(item)}</span>
            </li>
          ))}
        </ul>
      );

    case 'numberedList':
      return (
        <ol key={key} className="space-y-1.5 ml-1">
          {block.items.map((item, i) => (
            <li key={i} className="flex items-start gap-2.5 text-sm">
              <span className="text-purple-400/80 font-mono text-xs font-semibold mt-0.5 shrink-0 w-4">{i + 1}.</span>
              <span className="text-text-primary/90">{formatInlineText(item)}</span>
            </li>
          ))}
        </ol>
      );

    case 'code':
      return (
        <pre key={key} className="bg-black/30 rounded-lg px-3 py-2 text-xs font-mono text-text-secondary overflow-x-auto border border-white/5">
          {block.content}
        </pre>
      );

    case 'paragraph':
    default:
      return (
        <p key={key} className="text-sm leading-relaxed text-text-primary/90">
          {formatInlineText(block.text)}
        </p>
      );
  }
}

function MarkdownTable({ lines }) {
  if (lines.length < 2) return null;

  const parseRow = (line) => 
    line.split('|')
      .map(cell => cell.trim())
      .filter((cell, i, arr) => i > 0 && i < arr.length - 1 || cell);

  const headers = parseRow(lines[0]);
  const rows = lines.slice(2).map(parseRow).filter(row => row.length > 0);

  return (
    <div className="overflow-x-auto my-2">
      <table className="w-full text-xs border-collapse">
        <thead>
          <tr className="border-b border-white/10">
            {headers.map((h, i) => (
              <th key={i} className="text-left py-1.5 px-2 font-semibold text-purple-300/90 bg-white/[0.02]">
                {formatInlineText(h)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, ri) => (
            <tr key={ri} className="border-b border-white/5 hover:bg-white/[0.02]">
              {row.map((cell, ci) => (
                <td key={ci} className="py-1.5 px-2 text-text-primary/80">
                  {formatInlineText(cell)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function formatInlineText(text) {
  if (!text) return text;
  
  // Process patterns in order: bold, italic, ticket refs, percentages
  const parts = [];
  let remaining = text;
  let key = 0;

  // Bold: **text**
  while (remaining) {
    const boldMatch = remaining.match(/\*\*([^*]+)\*\*/);
    if (boldMatch) {
      const before = remaining.slice(0, boldMatch.index);
      if (before) parts.push(...processInnerText(before, key++));
      parts.push(
        <strong key={`bold-${key++}`} className="font-bold text-text-primary">
          {boldMatch[1]}
        </strong>
      );
      remaining = remaining.slice(boldMatch.index + boldMatch[0].length);
    } else {
      parts.push(...processInnerText(remaining, key));
      break;
    }
  }

  return parts;
}

function processInnerText(text, keyBase) {
  const parts = [];
  let key = keyBase;

  // Ticket reference: #123456
  const segments = text.split(/(#\d{5,})/g);
  
  for (const seg of segments) {
    if (/^#\d{5,}$/.test(seg)) {
      parts.push(
        <span key={`ticket-${key++}`} className="font-mono text-purple-400 font-semibold bg-purple-500/10 px-1 rounded">
          {seg}
        </span>
      );
    } else if (seg) {
      // Highlight percentages
      const pctSegments = seg.split(/(\d+\.?\d*%)/g);
      for (const pctSeg of pctSegments) {
        if (/^\d+\.?\d*%$/.test(pctSeg)) {
          // Color based on percentage value
          const value = parseFloat(pctSeg);
          let colorClass = 'text-green-400';
          if (value < 70) colorClass = 'text-red-400';
          else if (value < 80) colorClass = 'text-yellow-400';
          else if (value < 90) colorClass = 'text-blue-400';
          
          parts.push(
            <span key={`pct-${key++}`} className={`font-semibold ${colorClass}`}>
              {pctSeg}
            </span>
          );
        } else if (pctSeg) {
          // Highlight emojis
          parts.push(pctSeg);
        }
      }
    }
  }

  return parts.length ? parts : [text];
}
