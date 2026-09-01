'use client';

import { Lightbulb } from 'lucide-react';
import type { MemoryCategory, TodaysMemory } from '@/types/memory';

const CATEGORY_DOT: Record<MemoryCategory, string> = {
  pinned: 'bg-amber-400/40',
  preferences: 'bg-sky-400/40',
  projects: 'bg-emerald-400/40',
  relationships: 'bg-rose-400/40',
  goals: 'bg-violet-400/40',
  habits: 'bg-orange-400/40',
  dates: 'bg-cyan-400/40',
  conversations: 'bg-white/20',
};

interface TodaysLearningProps {
  memories: TodaysMemory[];
}

export function TodaysLearning({ memories }: TodaysLearningProps) {
  if (memories.length === 0) return null;

  return (
    <div className="memory-fade-in rounded-xl border border-white/[0.04] bg-white/[0.02] px-5 py-4">
      <div className="mb-3 flex items-center gap-2">
        <Lightbulb className="size-3.5 text-white/30" />
        <h3 className="font-sans text-[11px] font-medium tracking-[0.06em] text-white/30 uppercase">
          Today Nyra Learned
        </h3>
      </div>
      <div className="space-y-2.5">
        {memories.map((m, i) => (
          <div key={i} className="flex items-start gap-2.5">
            <div className={`mt-1.5 size-1.5 shrink-0 rounded-full ${CATEGORY_DOT[m.category]}`} />
            <p className="text-[12px] leading-[1.6] text-white/45">{m.content}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
