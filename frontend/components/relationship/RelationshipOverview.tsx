'use client';

import type { RelationshipMetric } from '@/types/relationship';

interface RelationshipOverviewProps {
  metrics: RelationshipMetric[];
  known_through: string[];
}

export function RelationshipOverview({ metrics, known_through }: RelationshipOverviewProps) {
  return (
    <div className="space-y-8">
      {/* Nyra knows you through */}
      <div>
        <h2 className="mb-4 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
          Nyra knows you through
        </h2>
        <div className="flex flex-wrap gap-2">
          {known_through.map((item) => (
            <span
              key={item}
              className="rel-fade-up rounded-full border border-white/[0.06] bg-white/[0.03] px-3.5 py-1.5 text-[12px] text-white/50"
            >
              {item}
            </span>
          ))}
        </div>
      </div>

      {/* Metrics */}
      <div>
        <h2 className="mb-4 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
          Relationship Overview
        </h2>
        <div className="space-y-4">
          {metrics.map((m, i) => (
            <div key={m.label} className="rel-fade-up" style={{ animationDelay: `${i * 80}ms` }}>
              <div className="mb-1.5 flex items-center justify-between">
                <span className="text-[13px] text-white/60">{m.label}</span>
                <span className="text-[11px] text-white/25">{Math.round(m.value * 100)}%</span>
              </div>
              <div className="h-1 overflow-hidden rounded-full bg-white/[0.04]">
                <div
                  className="rel-grow-width h-full rounded-full bg-white/15"
                  style={{ width: `${m.value * 100}%`, animationDelay: `${i * 100 + 200}ms` }}
                />
              </div>
              <p className="mt-1 text-[11px] text-white/20">{m.description}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
