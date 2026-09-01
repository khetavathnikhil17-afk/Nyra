'use client';

import { useRouter } from 'next/navigation';

export default function NotFound() {
  const router = useRouter();

  return (
    <div className="bg-background flex h-svh items-center justify-center">
      <div className="space-y-6 text-center">
        <div className="gold-gradient mx-auto flex size-16 items-center justify-center rounded-full shadow-lg">
          <span className="text-xl font-bold text-white">N</span>
        </div>
        <div className="space-y-2">
          <h1 className="font-serif text-[2rem] font-semibold tracking-[-0.025em]">404</h1>
          <p className="text-muted-foreground text-[14px]">This page does not exist.</p>
        </div>
        <button type="button" onClick={() => router.push('/')} className="btn-gold">
          Go Home
        </button>
      </div>
    </div>
  );
}
