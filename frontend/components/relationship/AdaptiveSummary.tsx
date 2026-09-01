'use client';

interface AdaptiveSummaryProps {
  summary: string;
}

export function AdaptiveSummary({ summary }: AdaptiveSummaryProps) {
  return (
    <div className="rel-fade-up rounded-xl border border-white/[0.04] bg-white/[0.02] px-6 py-5">
      <h2 className="mb-3 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
        How Nyra Sees You
      </h2>
      <p className="text-[14px] leading-[1.75] text-white/45 italic">&ldquo;{summary}&rdquo;</p>
    </div>
  );
}
