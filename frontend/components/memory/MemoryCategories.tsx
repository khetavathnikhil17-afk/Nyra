'use client';

import { useMemo } from 'react';
import {
  Brain,
  Calendar,
  Flag,
  Heart,
  MessageCircle,
  Pin,
  Star,
  Target,
  TrendingUp,
} from 'lucide-react';
import { CATEGORY_LABELS } from '@/hooks/useMemory';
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

interface MemoryCategoriesProps {
  grouped: Record<MemoryCategory, Memory[]>;
  activeCategory: MemoryCategory | null;
  onSelectCategory: (cat: MemoryCategory | null) => void;
}

const CATEGORY_ORDER: MemoryCategory[] = [
  'pinned',
  'preferences',
  'projects',
  'relationships',
  'goals',
  'habits',
  'dates',
  'conversations',
];

export function MemoryCategories({
  grouped,
  activeCategory,
  onSelectCategory,
}: MemoryCategoriesProps) {
  const categories = useMemo(
    () => CATEGORY_ORDER.filter((cat) => grouped[cat]?.length > 0),
    [grouped]
  );

  return (
    <div className="space-y-0.5">
      <button
        onClick={() => onSelectCategory(null)}
        className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] transition-all duration-200 ${
          activeCategory === null
            ? 'bg-white/[0.06] text-white/80'
            : 'text-white/40 hover:bg-white/[0.03] hover:text-white/60'
        }`}
      >
        <Brain className="size-3.5" />
        All Memories
      </button>
      {categories.map((cat) => {
        const Icon = CATEGORY_ICONS[cat] || Brain;
        const isActive = activeCategory === cat;
        return (
          <button
            key={cat}
            onClick={() => onSelectCategory(isActive ? null : cat)}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] ${
              isActive
                ? 'bg-white/[0.06] text-white/80'
                : 'text-white/40 hover:bg-white/[0.03] hover:text-white/60'
            }`}
          >
            <Icon className="size-3.5" />
            <span className="flex-1 text-left">{CATEGORY_LABELS[cat]}</span>
            <span className="text-[10px] text-white/20">{grouped[cat]?.length ?? 0}</span>
          </button>
        );
      })}
    </div>
  );
}
