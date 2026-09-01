'use client';

import { Search, X } from 'lucide-react';

interface MemorySearchProps {
  value: string;
  onChange: (v: string) => void;
}

export function MemorySearch({ value, onChange }: MemorySearchProps) {
  return (
    <div className="flex items-center gap-2 rounded-xl border border-white/[0.04] bg-white/[0.02] px-3 py-2 transition-all duration-[180ms] focus-within:border-[var(--nyra)]/20 focus-within:shadow-[0_0_0_1px_rgba(139,124,248,0.08),0_0_12px_rgba(139,124,248,0.06)] hover:border-white/[0.08]">
      <Search className="size-3.5 text-white/25" />
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Search memories..."
        aria-label="Search memories"
        className="flex-1 bg-transparent text-[12px] text-white/70 placeholder:text-white/20 focus:outline-none"
      />
      {value && (
        <button
          onClick={() => onChange('')}
          aria-label="Clear search"
          className="flex size-4 items-center justify-center rounded-md text-white/25 hover:text-white/50"
        >
          <X className="size-3" />
        </button>
      )}
    </div>
  );
}
