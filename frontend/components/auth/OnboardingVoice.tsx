'use client';

import { useState } from 'react';
import { Pause, Play } from 'lucide-react';
import type { OnboardingData } from '@/types/auth';
import { VOICE_OPTIONS } from '@/types/auth';

interface OnboardingVoiceProps {
  data: OnboardingData;
  onUpdate: (data: Partial<OnboardingData>) => void;
  onNext: () => void;
}

export function OnboardingVoice({ data, onUpdate, onNext }: OnboardingVoiceProps) {
  const [previewing, setPreviewing] = useState<string | null>(null);

  return (
    <div className="auth-fade-in flex flex-1 flex-col items-center justify-center">
      <div className="w-full max-w-[380px] space-y-6">
        <div className="space-y-1 text-center">
          <h2 className="font-serif text-[1.75rem] font-medium text-white/85">Choose a voice</h2>
          <p className="text-[14px] text-white/35">Preview and pick the one that feels right.</p>
        </div>

        <div className="space-y-2">
          {VOICE_OPTIONS.map((voice) => (
            <div
              key={voice.id}
              role="button"
              tabIndex={0}
              onClick={() => onUpdate({ voice_id: voice.id })}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onUpdate({ voice_id: voice.id });
                }
              }}
              className={`flex w-full items-center gap-4 rounded-xl px-5 py-4 text-left transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] ${
                data.voice_id === voice.id
                  ? 'border border-[#5090ff]/25 bg-[#5090ff]/[0.06]'
                  : 'border border-white/[0.04] bg-white/[0.02] hover:border-white/[0.08] hover:bg-white/[0.04]'
              }`}
            >
              <button
                type="button"
                aria-label={previewing === voice.id ? 'Pause preview' : 'Play preview'}
                onClick={(e) => {
                  e.stopPropagation();
                  setPreviewing(previewing === voice.id ? null : voice.id);
                }}
                className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-white/[0.04] text-white/30 transition-colors duration-[180ms] hover:bg-white/[0.08] hover:text-white/60"
              >
                {previewing === voice.id ? (
                  <Pause className="size-4" />
                ) : (
                  <Play className="size-4" />
                )}
              </button>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="text-[13px] font-medium text-white/65">{voice.name}</span>
                  {data.voice_id === voice.id && (
                    <span className="size-1.5 rounded-full bg-[#5090ff]/60" />
                  )}
                </div>
                <p className="mt-0.5 text-[11px] text-white/25">{voice.description}</p>
              </div>
            </div>
          ))}
        </div>

        <button
          type="button"
          onClick={onNext}
          disabled={!data.voice_id}
          className="w-full rounded-xl bg-[#5090ff] py-3 text-[14px] font-medium text-white transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-[#6aa0ff] active:scale-[0.98] disabled:opacity-30"
        >
          Continue
        </button>
      </div>
    </div>
  );
}
