'use client';

import { formatTimeUntil } from '@/lib/utils';
import type { UpcomingItem } from '@/types/activity';

const CATEGORY_ICONS: Record<string, string> = {
  memory: '\u{1F9E0}',
  conversation: '\u{1F4AC}',
  voice: '\u{1F3A4}',
  project: '\u{1F4C1}',
  goal: '\u{1F3AF}',
  learning: '\u{1F4D6}',
  relationship: '\u2764\uFE0F',
  system: '\u2699\uFE0F',
  security: '\u{1F512}',
};

interface UpcomingRemindersProps {
  items: UpcomingItem[];
}

export function UpcomingReminders({ items }: UpcomingRemindersProps) {
  return (
    <div className="act-soft-lift rounded-2xl border border-white/[0.04] bg-white/[0.02] p-5">
      <h3 className="mb-4 text-[13px] font-medium text-white/60">Upcoming</h3>
      {items.length > 0 ? (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.id}
              className="flex items-start gap-3 rounded-xl px-3 py-2.5 transition-colors duration-200 hover:bg-white/[0.02]"
            >
              <span className="mt-0.5 text-[13px]">
                {CATEGORY_ICONS[item.category] ?? '\u{1F514}'}
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-[12px] font-medium text-white/50">{item.title}</p>
                <p className="mt-0.5 text-[11px] text-white/25">{item.description}</p>
              </div>
              <span className="shrink-0 text-[10px] text-white/15">
                {formatTimeUntil(item.scheduledAt)}
              </span>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-[12px] text-white/20">No upcoming reminders.</p>
      )}
    </div>
  );
}
