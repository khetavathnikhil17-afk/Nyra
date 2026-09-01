'use client';

import type { TodaysLearning } from '@/types/activity';

interface TodaysSummaryProps {
  today: TodaysLearning;
}

export function TodaysSummary({ today }: TodaysSummaryProps) {
  return (
    <div className="act-soft-lift rounded-2xl border border-white/[0.04] bg-white/[0.02] p-5">
      <div className="mb-4 flex items-center gap-2.5">
        <span className="text-[15px]">{'\u{1F4A1}'}</span>
        <h3 className="text-[13px] font-medium text-white/60">Today Nyra learned</h3>
      </div>
      {today.items.length > 0 ? (
        <ul className="space-y-2.5">
          {today.items.map((item, i) => (
            <li
              key={i}
              className="flex items-start gap-2.5 text-[12px] leading-[1.6] text-white/40"
            >
              <span className="mt-1 size-1 shrink-0 rounded-full bg-[var(--accent)]/40" />
              {item}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-[12px] text-white/20">Nothing new today. Nyra is listening.</p>
      )}
    </div>
  );
}
