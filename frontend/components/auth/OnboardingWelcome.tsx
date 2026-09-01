'use client';

import Image from 'next/image';

export function OnboardingWelcome({ onNext }: { onNext: () => void }) {
  return (
    <div className="auth-fade-in flex flex-1 flex-col items-center justify-center text-center">
      <div className="mb-8">
        <Image
          src="/nyra-avatar.jpg"
          alt=""
          width={80}
          height={80}
          className="mx-auto rounded-3xl object-cover"
        />
      </div>

      <h1 className="mb-3 font-serif text-[2.5rem] font-medium text-white/90">I&apos;m Nyra.</h1>

      <p className="mb-2 max-w-[320px] text-[16px] leading-[1.7] text-white/45">
        An AI companion that remembers, learns, and grows with you.
      </p>
      <p className="mb-10 max-w-[300px] text-[14px] leading-[1.6] text-white/25">
        Every conversation shapes how I understand you. Let&apos;s get started.
      </p>

      <button
        onClick={onNext}
        className="rounded-xl bg-[#5090ff] px-8 py-3 text-[14px] font-medium text-white transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-[#6aa0ff] active:scale-[0.98]"
      >
        Let&apos;s begin
      </button>
    </div>
  );
}
