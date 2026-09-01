'use client';

import { useState } from 'react';
import { Mic, Paperclip, Send } from 'lucide-react';
import { toast } from 'sonner';

interface ChatInputProps {
  onSend: (content: string) => void;
  onMicToggle: () => void;
  sending: boolean;
}

export function ChatInput({ onSend, onMicToggle, sending }: ChatInputProps) {
  const [input, setInput] = useState('');

  const handleSubmit = () => {
    if (!input.trim() || sending) return;
    onSend(input.trim());
    setInput('');
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="border-t border-white/[0.04] bg-[#0a0e1a]/60 px-6 py-4 backdrop-blur-xl">
      <div className="mx-auto max-w-[720px]">
        <div className="flex items-end gap-3 rounded-2xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] focus-within:border-[var(--nyra)]/20 focus-within:shadow-[0_0_0_1px_rgba(139,124,248,0.08),0_0_12px_rgba(139,124,248,0.06)] hover:border-white/[0.1]">
          {/* Left actions */}
          <button
            type="button"
            aria-label="Attach file"
            onClick={() => {
              toast('File attachments coming soon');
            }}
            className="mb-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg text-white/25 transition-colors duration-[180ms] hover:bg-white/[0.04] hover:text-white/50"
          >
            <Paperclip className="size-4" />
          </button>

          {/* Input */}
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Message Nyra..."
            rows={1}
            className="max-h-[120px] min-h-[24px] flex-1 resize-none bg-transparent text-[14px] leading-[1.6] text-white/80 placeholder:text-white/20 focus:outline-none"
            onInput={(e) => {
              const t = e.currentTarget;
              t.style.height = 'auto';
              t.style.height = `${Math.min(t.scrollHeight, 120)}px`;
            }}
          />

          {/* Right actions */}
          <div className="mb-0.5 flex items-center gap-1.5">
            <button
              type="button"
              aria-label="Toggle microphone"
              onClick={onMicToggle}
              className="flex size-8 items-center justify-center rounded-lg text-white/25 transition-colors duration-[180ms] hover:bg-white/[0.04] hover:text-white/50"
            >
              <Mic className="size-4" />
            </button>
            <button
              type="button"
              aria-label="Send message"
              onClick={handleSubmit}
              disabled={!input.trim() || sending}
              className="flex size-8 items-center justify-center rounded-lg bg-white/[0.06] text-white/40 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-white/[0.1] hover:text-white/70 active:scale-95 disabled:opacity-25 disabled:hover:bg-white/[0.06] disabled:hover:text-white/40"
            >
              {sending ? <div className="spinner spinner-sm" /> : <Send className="size-3.5" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
