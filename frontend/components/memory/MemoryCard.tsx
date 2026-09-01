'use client';

import {
  Brain,
  Calendar,
  Flag,
  Hash,
  Heart,
  MessageCircle,
  Pin,
  Star,
  Target,
  TrendingUp,
} from 'lucide-react';
import type { Memory, MemoryCategory } from '@/types/memory';

const CATEGORY_ICONS: Record<MemoryCategory, typeof Brain> = {
  pinned: Pin,
  preferences: Star,
  projects: Target,
  relationships: Heart,
  goals: Flag,
  habits: TrendingUp,
  dates: Calendar,
  conversations: MessageCircle,
};

const CATEGORY_COLORS: Record<MemoryCategory, string> = {
  pinned: 'text-amber-400/70',
  preferences: 'text-sky-400/60',
  projects: 'text-emerald-400/60',
  relationships: 'text-rose-400/60',
  goals: 'text-violet-400/60',
  habits: 'text-orange-400/60',
  dates: 'text-cyan-400/60',
  conversations: 'text-white/30',
};

interface MemoryCardProps {
  memory: Memory;
  isSelected: boolean;
  onSelect: (m: Memory) => void;
  onTogglePin?: (id: string) => void;
  style?: React.CSSProperties;
}

export function MemoryCard({ memory, isSelected, onSelect, style }: MemoryCardProps) {
  const Icon = CATEGORY_ICONS[memory.category] || Brain;
  const iconColor = CATEGORY_COLORS[memory.category] || 'text-white/30';

  return (
    <button
      onClick={() => onSelect(memory)}
      style={style}
      className={`memory-card memory-fade-in w-full rounded-xl border px-5 py-4 text-left transition-all duration-200 ${
        isSelected
          ? 'memory-card-selected border-white/[0.1] bg-white/[0.06]'
          : 'border-white/[0.04] bg-white/[0.02] hover:border-white/[0.08] hover:bg-white/[0.04]'
      }`}
    >
      <div className="mb-2.5 flex items-center gap-2.5">
        <div className={`flex size-6 items-center justify-center rounded-md bg-white/[0.04]`}>
          <Icon className={`size-3.5 ${iconColor}`} />
        </div>
        <span className="text-[10px] font-medium tracking-[0.06em] text-white/25 uppercase">
          {memory.category}
        </span>
        {memory.pinned && <Pin className="size-3 text-amber-400/50" />}
        <span className="ml-auto text-[10px] text-white/15">
          {new Date(memory.learned_at).toLocaleDateString([], {
            month: 'short',
            day: 'numeric',
          })}
        </span>
      </div>

      <p className="mb-3 text-[13px] leading-[1.65] text-white/65">{memory.content}</p>

      <div className="flex items-center gap-3">
        <div className="flex items-center gap-1.5">
          <div className="h-1 w-12 overflow-hidden rounded-full bg-white/[0.06]">
            <div
              className="progress-fill h-full rounded-full bg-white/20"
              style={{ width: `${memory.confidence * 100}%` }}
            />
          </div>
          <span className="text-[10px] text-white/20">{Math.round(memory.confidence * 100)}%</span>
        </div>
        <div className="flex items-center gap-1">
          {Array.from({ length: 5 }).map((_, i) => (
            <div
              key={i}
              className={`size-1 rounded-full ${
                i < memory.importance ? 'bg-white/25' : 'bg-white/[0.06]'
              }`}
            />
          ))}
        </div>
        {memory.emotion_tag && (
          <span className="ml-auto rounded-full bg-white/[0.04] px-2 py-0.5 text-[10px] text-white/30">
            {memory.emotion_tag}
          </span>
        )}
        {memory.tags.length > 0 && (
          <div className="flex items-center gap-1">
            {memory.tags.slice(0, 2).map((tag) => (
              <span key={tag} className="flex items-center gap-0.5 text-[10px] text-white/20">
                <Hash className="size-2" />
                {tag}
              </span>
            ))}
          </div>
        )}
      </div>
    </button>
  );
}
