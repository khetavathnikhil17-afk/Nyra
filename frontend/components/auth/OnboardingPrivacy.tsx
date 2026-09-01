'use client';

import type { OnboardingData } from '@/types/auth';

interface OnboardingPrivacyProps {
  data: OnboardingData;
  onUpdate: (data: Partial<OnboardingData>) => void;
  onNext: () => void;
}

export function OnboardingPrivacy({ data, onUpdate, onNext }: OnboardingPrivacyProps) {
  const toggles: {
    key: keyof Pick<
      OnboardingData,
      'memory_enabled' | 'cloud_backup' | 'learning_enabled' | 'analytics_enabled'
    >;
    label: string;
    description: string;
  }[] = [
    {
      key: 'memory_enabled',
      label: 'Conversation Memory',
      description: 'Nyra remembers your conversations to build context over time.',
    },
    {
      key: 'cloud_backup',
      label: 'Cloud Backup',
      description: 'Your memories are securely backed up across devices.',
    },
    {
      key: 'learning_enabled',
      label: 'Learning',
      description: 'Nyra adapts its personality based on your preferences.',
    },
    {
      key: 'analytics_enabled',
      label: 'Analytics',
      description: 'Anonymous usage data helps improve the experience.',
    },
  ];

  return (
    <div className="auth-fade-in flex flex-1 flex-col items-center justify-center">
      <div className="w-full max-w-[380px] space-y-6">
        <div className="space-y-1 text-center">
          <h2 className="font-serif text-[1.75rem] font-medium text-white/85">Privacy</h2>
          <p className="text-[14px] text-white/35">
            Nyra remembers because you choose to let her. Your data stays yours.
          </p>
        </div>

        <div className="space-y-1">
          {toggles.map((t) => (
            <div
              key={t.key}
              className="flex items-center justify-between gap-4 rounded-lg px-3 py-3.5 transition-colors duration-[180ms] hover:bg-white/[0.02]"
            >
              <div className="min-w-0 flex-1">
                <span className="block text-[13px] text-white/55">{t.label}</span>
                <span className="block text-[11px] text-white/20">{t.description}</span>
              </div>
              <button
                onClick={() => onUpdate({ [t.key]: !data[t.key] })}
                className={`toggle-switch ${data[t.key] ? 'active' : ''}`}
              >
                <div className="toggle-knob" />
              </button>
            </div>
          ))}
        </div>

        <button
          onClick={onNext}
          className="w-full rounded-xl bg-[#5090ff] py-3 text-[14px] font-medium text-white transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-[#6aa0ff] active:scale-[0.98]"
        >
          Finish
        </button>
      </div>
    </div>
  );
}
