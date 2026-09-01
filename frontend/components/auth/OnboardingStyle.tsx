'use client';

import type { OnboardingData } from '@/types/auth';
import { COMMUNICATION_STYLES } from '@/types/auth';

interface OnboardingStyleProps {
  data: OnboardingData;
  onUpdate: (data: Partial<OnboardingData>) => void;
  onNext: () => void;
}

export function OnboardingStyle({ data, onUpdate, onNext }: OnboardingStyleProps) {
  return (
    <div className="auth-fade-in flex flex-1 flex-col items-center justify-center">
      <div className="w-full max-w-[420px] space-y-6">
        <div className="space-y-1 text-center">
          <h2 className="font-serif text-[1.75rem] font-medium text-white/85">
            Communication style
          </h2>
          <p className="text-[14px] text-white/35">How should Nyra talk to you?</p>
        </div>

        <div className="grid grid-cols-1 gap-2">
          {COMMUNICATION_STYLES.map((style) => (
            <button
              key={style.id}
              onClick={() => onUpdate({ communication_style: style.id })}
              className={`style-card flex items-center gap-4 rounded-xl px-5 py-4 text-left ${
                data.communication_style === style.id ? 'selected' : ''
              }`}
            >
              <div
                className={`flex size-8 shrink-0 items-center justify-center rounded-lg ${
                  data.communication_style === style.id
                    ? 'bg-[#5090ff]/20 text-[#5090ff]'
                    : 'bg-white/[0.04] text-white/25'
                }`}
              >
                <span className="text-[14px]">
                  {style.id === 'professional' && '\u2728'}
                  {style.id === 'friendly' && '\u{1F60A}'}
                  {style.id === 'balanced' && '\u2696\uFE0F'}
                  {style.id === 'creative' && '\u{1F3A8}'}
                  {style.id === 'technical' && '\u{1F527}'}
                </span>
              </div>
              <div className="min-w-0 flex-1">
                <span className="block text-[13px] font-medium text-white/65">{style.label}</span>
                <span className="block text-[11px] text-white/25">{style.description}</span>
              </div>
              {data.communication_style === style.id && (
                <div className="size-2 shrink-0 rounded-full bg-[#5090ff]/60" />
              )}
            </button>
          ))}
        </div>

        <button
          onClick={onNext}
          disabled={!data.communication_style}
          className="w-full rounded-xl bg-[#5090ff] py-3 text-[14px] font-medium text-white transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-[#6aa0ff] active:scale-[0.98] disabled:opacity-30"
        >
          Continue
        </button>
      </div>
    </div>
  );
}
