'use client';

import { useMemo } from 'react';
import type { Memory, MemoryCategory } from '@/types/memory';
import { MemoryCard } from './MemoryCard';

const CATEGORY_LABELS: Record<MemoryCategory, string> = {
  pinned: 'Pinned Memories',
  preferences: 'Preferences',
  projects: 'Projects',
  relationships: 'Relationships',
  goals: 'Goals',
  habits: 'Habits',
  dates: 'Important Dates',
  conversations: 'Conversations',
};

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

interface MemoryTimelineProps {
  grouped: Record<MemoryCategory, Memory[]>;
  selectedMemory: Memory | null;
  onSelect: (m: Memory) => void;
  onTogglePin: (id: string) => void;
}

export function MemoryTimeline({
  grouped,
  selectedMemory,
  onSelect,
  onTogglePin,
}: MemoryTimelineProps) {
  const orderedCategories = useMemo(
    () => CATEGORY_ORDER.filter((cat) => grouped[cat]?.length > 0),
    [grouped]
  );

  if (orderedCategories.length === 0) {
    return (
      <div className="flex h-48 items-center justify-center">
        <p className="text-[14px] text-white/25">No memories found</p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {orderedCategories.map((cat) => (
        <div key={cat}>
          <div className="mb-3 flex items-center gap-2">
            <h3 className="font-sans text-[11px] font-medium tracking-[0.06em] text-white/30 uppercase">
              {CATEGORY_LABELS[cat]}
            </h3>
            <span className="text-[10px] text-white/15">{grouped[cat].length}</span>
          </div>
          <div className="space-y-2">
            {grouped[cat].map((memory, i) => (
              <MemoryCard
                key={memory.id}
                memory={memory}
                isSelected={selectedMemory?.id === memory.id}
                onSelect={onSelect}
                onTogglePin={onTogglePin}
                style={{ animationDelay: `${i * 40}ms` }}
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
