'use client';

import { useRouter } from 'next/navigation';

export default function Error({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const router = useRouter();

  return (
    <div className="bg-background flex h-svh items-center justify-center">
      <div className="space-y-6 text-center">
        <div className="bg-destructive/10 mx-auto flex size-16 items-center justify-center rounded-full">
          <span className="text-destructive text-xl font-bold">!</span>
        </div>
        <div className="space-y-2">
          <h1 className="font-serif text-[2rem] font-semibold tracking-[-0.025em]">
            Something went wrong
          </h1>
          <p className="text-muted-foreground text-[14px]">
            An unexpected error occurred. Please try again.
          </p>
        </div>
        <div className="flex items-center justify-center gap-3">
          <button type="button" onClick={reset} className="btn-gold">
            Try Again
          </button>
          <button
            type="button"
            onClick={() => router.push('/')}
            className="rounded-xl border border-white/[0.06] bg-white/[0.03] px-5 py-2.5 text-[13px] text-white/60 transition-all duration-[180ms] hover:border-white/[0.12] hover:text-white/80"
          >
            Go Home
          </button>
        </div>
      </div>
    </div>
  );
}
