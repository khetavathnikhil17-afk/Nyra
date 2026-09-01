'use client';

import type { Achievement } from '@/types/relationship';

interface AchievementsProps {
  achievements: Achievement[];
}

export function Achievements({ achievements }: AchievementsProps) {
  return (
    <div>
      <h2 className="mb-4 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
        Milestones
      </h2>
      <div className="space-y-2">
        {achievements.map((a, i) => (
          <div
            key={i}
            className="rel-fade-up rounded-xl border border-white/[0.04] bg-white/[0.02] px-5 py-4 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:border-white/[0.08] hover:bg-white/[0.03]"
            style={{ animationDelay: `${i * 80}ms` }}
          >
            <p className="text-[13px] font-medium text-white/60">{a.title}</p>
            <p className="mt-1 text-[12px] text-white/25">{a.description}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
