'use client';

import type { ConversationInsight } from '@/types/relationship';

interface ConversationInsightsProps {
  insights: ConversationInsight[];
}

export function ConversationInsights({ insights }: ConversationInsightsProps) {
  return (
    <div>
      <h2 className="mb-4 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
        Conversation Insights
      </h2>
      <div className="grid grid-cols-2 gap-2">
        {insights.map((insight, i) => (
          <div
            key={insight.label}
            className="rel-fade-up rounded-xl border border-white/[0.04] bg-white/[0.02] px-4 py-3.5"
            style={{ animationDelay: `${i * 50}ms` }}
          >
            <span className="mb-1 block text-[10px] text-white/20">{insight.label}</span>
            <span className="text-[14px] font-medium text-white/60">{insight.value}</span>
            {insight.detail && (
              <span className="mt-0.5 block text-[10px] text-white/15">{insight.detail}</span>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
