'use client';

import { Brain, Heart, MessageCircle, Sparkles, Star } from 'lucide-react';
import type { Milestone } from '@/types/relationship';

interface MilestonesTimelineProps {
  milestones: Milestone[];
}

const ICON_MAP: Record<string, typeof Sparkles> = {
  sparkle: Sparkles,
  brain: Brain,
  chat: MessageCircle,
  heart: Heart,
  star: Star,
};

export function MilestonesTimeline({ milestones }: MilestonesTimelineProps) {
  return (
    <div>
      <h2 className="mb-5 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
        Milestones
      </h2>
      <div className="relative ml-3 space-y-0">
        {/* Vertical line */}
        <div className="absolute top-2 bottom-2 left-0 w-px bg-white/[0.06]" />

        {milestones.map((m, i) => {
          const Icon = ICON_MAP[m.icon] || Sparkles;
          return (
            <div
              key={m.id}
              className="rel-timeline-reveal relative flex gap-4 py-4"
              style={{ animationDelay: `${i * 100}ms` }}
            >
              {/* Dot */}
              <div className="relative z-10 flex size-6 shrink-0 items-center justify-center rounded-full border border-white/[0.08] bg-[#060b18]">
                <Icon className="size-3 text-white/30" />
              </div>

              {/* Content */}
              <div className="flex-1">
                <div className="flex items-baseline gap-2">
                  <span className="text-[13px] font-medium text-white/65">{m.title}</span>
                  <span className="text-[10px] text-white/20">{formatDate(m.date)}</span>
                </div>
                <p className="mt-0.5 text-[12px] text-white/25">{m.description}</p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString([], {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  } catch {
    return '';
  }
}
