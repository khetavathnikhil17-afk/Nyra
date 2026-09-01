'use client';

import { Brain, Heart, MessageCircle, Pin, Star, Target, TrendingUp } from 'lucide-react';
import { CountUp } from '@/components/ui/Transitions';
import type { MemoryStats as MemoryStatsType } from '@/types/memory';

interface MemoryStatsProps {
  stats: MemoryStatsType | null;
}

interface StatItem {
  key: string;
  label: string;
  icon: typeof Brain;
  suffix?: string;
  format?: (v: number) => string;
}

const STAT_ITEMS: StatItem[] = [
  { key: 'total', label: 'Total Memories', icon: Brain },
  { key: 'pinned', label: 'Pinned', icon: Pin },
  { key: 'projects', label: 'Projects', icon: Target },
  { key: 'preferences', label: 'Preferences', icon: Star },
  { key: 'longest_conversation', label: 'Longest Chat', icon: MessageCircle, suffix: ' msgs' },
  { key: 'relationship_score', label: 'Relationship', icon: Heart, suffix: '/10' },
  {
    key: 'avg_confidence',
    label: 'Confidence',
    icon: TrendingUp,
    format: (v: number) => `${Math.round(v * 100)}%`,
  },
];

export function MemoryStats({ stats }: MemoryStatsProps) {
  if (!stats) return null;

  return (
    <div className="grid grid-cols-4 gap-2">
      {STAT_ITEMS.map((item) => {
        const Icon = item.icon;
        const rawValue = (stats as unknown as Record<string, number>)[item.key];
        const value = item.format ? item.format(rawValue) : `${rawValue}${item.suffix ?? ''}`;

        return (
          <div
            key={item.key}
            className="memory-fade-in rounded-xl border border-white/[0.04] bg-white/[0.02] px-3.5 py-3"
          >
            <div className="mb-1.5 flex items-center gap-1.5">
              <Icon className="size-3 text-white/20" />
              <span className="text-[10px] text-white/20">{item.label}</span>
            </div>
            <p className="text-[15px] font-medium text-white/60">
              {item.format ? value : <CountUp value={rawValue} className="count-up" />}
              {item.suffix && !item.format && (
                <span className="text-[12px] text-white/30">{item.suffix}</span>
              )}
            </p>
          </div>
        );
      })}
    </div>
  );
}
