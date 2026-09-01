'use client';

import { useRouter } from 'next/navigation';

export function OnboardingComplete() {
  const router = useRouter();

  return (
    <div className="auth-success flex flex-1 flex-col items-center justify-center text-center">
      {/* Success check */}
      <div className="mb-8">
        <svg width="64" height="64" viewBox="0 0 64 64" fill="none" className="mx-auto">
          <circle cx="32" cy="32" r="30" stroke="rgba(80,144,255,0.2)" strokeWidth="1.5" />
          <path
            d="M20 32l8 8 16-16"
            stroke="#5090ff"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="auth-check-draw"
          />
        </svg>
      </div>

      <h1 className="mb-3 font-serif text-[2.25rem] font-medium text-white/90">
        Nice to meet you.
      </h1>
      <p className="mb-10 max-w-[300px] text-[15px] leading-[1.7] text-white/40">
        We&apos;ll learn together. Every conversation brings us closer.
      </p>

      <button
        onClick={() => router.push('/dashboard/chat')}
        className="rounded-xl bg-[#5090ff] px-10 py-3 text-[14px] font-medium text-white transition-all duration-200 hover:bg-[#6aa0ff]"
      >
        Start Talking
      </button>
    </div>
  );
}
