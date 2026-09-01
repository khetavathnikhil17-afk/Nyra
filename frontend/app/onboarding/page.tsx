'use client';

import { BackgroundScene } from '@/components/app/background-scene';
import { OnboardingFlow } from '@/components/auth/OnboardingFlow';
import '@/components/auth/auth.css';

export default function OnboardingPage() {
  return (
    <div className="relative min-h-svh w-full overflow-hidden">
      <BackgroundScene />
      <div className="relative z-10">
        <OnboardingFlow />
      </div>
    </div>
  );
}
