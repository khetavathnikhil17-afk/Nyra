'use client';

import type { PersonalityTrait } from '@/types/relationship';

interface PersonalityAdaptationProps {
  traits: PersonalityTrait[];
}

export function PersonalityAdaptation({ traits }: PersonalityAdaptationProps) {
  return (
    <div>
      <h2 className="mb-4 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
        Personality Adaptation
      </h2>
      <div className="space-y-3">
        {traits.map((t, i) => (
          <div
            key={t.label}
            className="rel-fade-up rounded-xl border border-white/[0.04] bg-white/[0.02] px-5 py-4 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:border-white/[0.08] hover:bg-white/[0.03]"
            style={{ animationDelay: `${i * 60}ms` }}
          >
            <div className="mb-1.5 flex items-center justify-between">
              <span className="text-[13px] font-medium text-white/65">{t.label}</span>
              <span className="rounded-full bg-white/[0.04] px-2.5 py-0.5 text-[11px] text-white/40">
                {t.value}
              </span>
            </div>
            <p className="text-[12px] leading-[1.6] text-white/30">{t.description}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
