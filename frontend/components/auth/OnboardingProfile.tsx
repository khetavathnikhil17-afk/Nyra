'use client';

import type { OnboardingData } from '@/types/auth';
import { TIMEZONES } from '@/types/auth';

interface OnboardingProfileProps {
  data: OnboardingData;
  onUpdate: (data: Partial<OnboardingData>) => void;
  onNext: () => void;
}

export function OnboardingProfile({ data, onUpdate, onNext }: OnboardingProfileProps) {
  return (
    <div className="auth-fade-in flex flex-1 flex-col items-center justify-center">
      <div className="w-full max-w-[360px] space-y-6">
        <div className="space-y-1 text-center">
          <h2 className="font-serif text-[1.75rem] font-medium text-white/85">About you</h2>
          <p className="text-[14px] text-white/35">Help me know you better.</p>
        </div>

        <div className="space-y-4">
          <div>
            <label className="mb-1.5 block text-[11px] text-white/30">Name</label>
            <input
              type="text"
              value={data.name}
              onChange={(e) => onUpdate({ name: e.target.value })}
              placeholder="Your name"
              className="w-full rounded-xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 text-[14px] text-white/80 transition-all duration-[180ms] placeholder:text-white/20 focus:border-[var(--nyra)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.1),0_0_16px_rgba(139,124,248,0.08)] focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-[11px] text-white/30">
              Nickname <span className="text-white/15">(optional)</span>
            </label>
            <input
              type="text"
              value={data.nickname}
              onChange={(e) => onUpdate({ nickname: e.target.value })}
              placeholder="What should Nyra call you?"
              className="w-full rounded-xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 text-[14px] text-white/80 transition-all duration-[180ms] placeholder:text-white/20 focus:border-[var(--nyra)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.1),0_0_16px_rgba(139,124,248,0.08)] focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-[11px] text-white/30">
              Pronouns <span className="text-white/15">(optional)</span>
            </label>
            <input
              type="text"
              value={data.pronouns}
              onChange={(e) => onUpdate({ pronouns: e.target.value })}
              placeholder="e.g. they/them"
              className="w-full rounded-xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 text-[14px] text-white/80 transition-all duration-[180ms] placeholder:text-white/20 focus:border-[var(--nyra)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.1),0_0_16px_rgba(139,124,248,0.08)] focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-[11px] text-white/30">Timezone</label>
            <select
              value={data.timezone}
              onChange={(e) => onUpdate({ timezone: e.target.value })}
              className="w-full appearance-none rounded-xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 text-[14px] text-white/80 transition-all duration-[180ms] focus:border-[var(--nyra)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.1),0_0_16px_rgba(139,124,248,0.08)] focus:outline-none"
            >
              <option value="" className="bg-[#0d1117]">
                Select timezone
              </option>
              {TIMEZONES.map((tz) => (
                <option key={tz} value={tz} className="bg-[#0d1117]">
                  {tz}
                </option>
              ))}
            </select>
          </div>
        </div>

        <button
          onClick={onNext}
          disabled={!data.name.trim()}
          className="w-full rounded-xl bg-[#5090ff] py-3 text-[14px] font-medium text-white transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-[#6aa0ff] active:scale-[0.98] disabled:opacity-30"
        >
          Continue
        </button>
      </div>
    </div>
  );
}
