'use client';

import { Brain, Calendar, Heart, Smile, Sparkles, TrendingUp } from 'lucide-react';
import type { ContextData } from '@/types/chat';

interface ContextPanelProps {
  context: ContextData | null;
  open: boolean;
}

export function ContextPanel({ context, open }: ContextPanelProps) {
  if (!open) return null;

  return (
    <aside className="panel-enter h-full w-[280px] shrink-0 overflow-y-auto border-l border-white/[0.04] bg-[#0a0e1a]/60 backdrop-blur-xl">
      <div className="space-y-6 p-5">
        <Section icon={<Smile className="size-3.5" />} title="Current Mood">
          <p className="text-[13px] text-white/50">{context?.mood || 'Calm'}</p>
        </Section>

        <Section icon={<Heart className="size-3.5" />} title="Relationship">
          <p className="text-[13px] text-white/50">
            {context?.relationship_stage || 'Getting to know you'}
          </p>
        </Section>

        <Section icon={<TrendingUp className="size-3.5" />} title="Insights">
          {context?.insights && context.insights.length > 0 ? (
            <ul className="space-y-1.5">
              {context.insights.slice(0, 3).map((insight, i) => (
                <li key={i} className="text-[12px] leading-[1.5] text-white/40">
                  {insight}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[12px] text-white/25">No insights yet</p>
          )}
        </Section>

        <Section icon={<Calendar className="size-3.5" />} title="Today">
          <p className="text-[12px] leading-[1.6] text-white/40">
            {context?.today_summary || 'No activity today'}
          </p>
        </Section>

        <Section icon={<Brain className="size-3.5" />} title="Recent Memories">
          {context?.recent_memories && context.recent_memories.length > 0 ? (
            <div className="space-y-2">
              {context.recent_memories.slice(0, 4).map((mem, i) => (
                <div
                  key={i}
                  className="rounded-lg border border-white/[0.04] bg-white/[0.02] px-3 py-2"
                >
                  <p className="line-clamp-2 text-[11px] leading-[1.5] text-white/35">
                    {mem.content}
                  </p>
                  <span className="mt-1 block text-[10px] text-white/15">
                    {new Date(mem.created_at).toLocaleDateString()}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-[12px] text-white/25">No recent memories</p>
          )}
        </Section>

        <Section icon={<Sparkles className="size-3.5" />} title="Memory Timeline">
          {context?.memory_timeline && context.memory_timeline.length > 0 ? (
            <div className="space-y-1">
              {context.memory_timeline.slice(0, 7).map((entry, i) => (
                <div key={i} className="flex items-center justify-between text-[11px]">
                  <span className="text-white/30">{entry.date}</span>
                  <span className="text-white/20">{entry.count} memories</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-[12px] text-white/25">No timeline data</p>
          )}
        </Section>
      </div>
    </aside>
  );
}

function Section({
  icon,
  title,
  children,
}: {
  icon: React.ReactNode;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <div className="mb-2.5 flex items-center gap-2">
        <span className="text-white/30">{icon}</span>
        <h4 className="font-sans text-[11px] font-medium tracking-[0.06em] text-white/30 uppercase">
          {title}
        </h4>
      </div>
      {children}
    </div>
  );
}
