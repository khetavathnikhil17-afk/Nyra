'use client';

import { useState } from 'react';
import type { OnboardingData, OnboardingStep } from '@/types/auth';
import { OnboardingComplete } from './OnboardingComplete';
import { OnboardingPrivacy } from './OnboardingPrivacy';
import { OnboardingProfile } from './OnboardingProfile';
import { OnboardingStyle } from './OnboardingStyle';
import { OnboardingVoice } from './OnboardingVoice';
import { OnboardingWelcome } from './OnboardingWelcome';

const STEPS: OnboardingStep[] = ['welcome', 'profile', 'style', 'voice', 'privacy', 'complete'];

export function OnboardingFlow() {
  const [step, setStep] = useState<OnboardingStep>('welcome');
  const [data, setData] = useState<OnboardingData>({
    name: '',
    nickname: '',
    pronouns: '',
    timezone: '',
    communication_style: '',
    voice_id: '',
    memory_enabled: true,
    cloud_backup: true,
    learning_enabled: true,
    analytics_enabled: false,
  });

  const currentIndex = STEPS.indexOf(step);

  const goNext = () => {
    if (currentIndex < STEPS.length - 1) {
      setStep(STEPS[currentIndex + 1]);
    }
  };

  const updateData = (partial: Partial<OnboardingData>) => {
    setData((prev) => ({ ...prev, ...partial }));
  };

  return (
    <div className="flex min-h-svh w-full flex-col">
      {/* Progress dots */}
      {step !== 'welcome' && step !== 'complete' && (
        <div className="flex items-center justify-center gap-2 pt-8">
          {STEPS.slice(1, -1).map((s, i) => (
            <div
              key={s}
              className={`size-1.5 rounded-full transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] ${
                STEPS.indexOf(step) > i + 1
                  ? 'bg-[#5090ff]/40'
                  : STEPS.indexOf(step) === i + 1
                    ? 'bg-[#5090ff]/80'
                    : 'bg-white/[0.08]'
              }`}
            />
          ))}
        </div>
      )}

      {/* Step content */}
      <div className="flex flex-1 flex-col">
        {step === 'welcome' && <OnboardingWelcome onNext={goNext} />}
        {step === 'profile' && (
          <OnboardingProfile data={data} onUpdate={updateData} onNext={goNext} />
        )}
        {step === 'style' && <OnboardingStyle data={data} onUpdate={updateData} onNext={goNext} />}
        {step === 'voice' && <OnboardingVoice data={data} onUpdate={updateData} onNext={goNext} />}
        {step === 'privacy' && (
          <OnboardingPrivacy data={data} onUpdate={updateData} onNext={goNext} />
        )}
        {step === 'complete' && <OnboardingComplete />}
      </div>
    </div>
  );
}
