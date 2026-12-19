'use client';
import { useEffect, useRef, useState } from 'react';
import { api } from '@/utils/api';
import { ArrowUp, Sparkles } from 'lucide-react';

interface ChatMessage {
  sender: 'user' | 'ai';
  text: string;
}

export default function AIChatView() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    { sender: 'ai', text: 'What would you like to know about your spending?' }
  ]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const history = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (history.current) history.current.scrollTop = history.current.scrollHeight;
  }, [messages, sending]);

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || sending) return;

    const userMsg = input.trim();
    setInput('');
    setMessages((prev) => [...prev, { sender: 'user', text: userMsg }]);
    setSending(true);

    try {
      const res = await api.post('/api/v1/chat/', {
        message: userMsg,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        history: messages.slice(1).slice(-6).map(turn => ({
          role: turn.sender === 'ai' ? 'assistant' : 'user',
          content: turn.text.slice(0, 2000),
        })),
      });
      setMessages((prev) => [...prev, { sender: 'ai', text: res.data.response }]);
    } catch {
      setMessages((prev) => [...prev, { sender: 'ai', text: 'I couldn’t get a response. Please try again.' }]);
    } finally {
      setSending(false);
    }
  };

  return (
    <main className="mx-auto flex h-[calc(100dvh-65px)] max-w-5xl flex-col gap-5 p-4 sm:p-7 md:h-dvh xl:p-10">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">AI Assistant</h1>
        <p className="mt-1.5 text-sm text-muted">Explore your transactions, categories and spending patterns.</p>
      </header>
      <div ref={history} role="log" aria-label="Conversation" className="min-h-0 flex-1 space-y-5 overflow-y-auto py-3">
        {messages.map(({ sender, text }, index) => (
          <div key={index} className={`flex items-start gap-3 ${sender === 'user' ? 'justify-end' : ''}`}>
            {sender === 'ai' && <Sparkles size={36} className="shrink-0 rounded-xl bg-mint/10 p-2 text-mint" />}
            <div className={`max-w-[82%] rounded-2xl border px-4 py-3 text-sm leading-6 whitespace-pre-wrap wrap-anywhere
              ${sender === 'user' ? 'rounded-tr-sm border-mint/20 bg-mint/10' : 'rounded-tl-sm border-line bg-panel'}`}>
              <span className="sr-only">{sender === 'ai' ? 'Assistant' : 'You'} </span>{text}
            </div>
          </div>
        ))}
        {sending && <div role="status" className="flex items-center gap-2 text-sm text-muted">
          <Sparkles size={18} className="animate-pulse text-mint" />Thinking…
        </div>}
      </div>
      <form onSubmit={handleSendMessage} className="card flex items-center gap-2 p-2 shadow-xl backdrop-blur-lg transition focus-within:border-mint/60">
        <input aria-label="Message" maxLength={4000} value={input} onChange={event => setInput(event.target.value)}
          placeholder="Ask about your spending…" readOnly={sending}
          className="min-w-0 flex-1 rounded-xl px-3 py-3 text-sm placeholder:text-muted" />
        <button aria-label="Send message" disabled={sending || !input.trim()} className="primary size-11 shrink-0 p-0">
          <ArrowUp size={20} />
        </button>
      </form>
    </main>
  );
}
