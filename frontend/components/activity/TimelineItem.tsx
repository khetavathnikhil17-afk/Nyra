'use client';

import { formatTimeAgo } from '@/lib/utils';
import type { ActivityEvent } from '@/types/activity';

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

interface TimelineItemProps {
  event: ActivityEvent;
  index: number;
  onSelect: (event: ActivityEvent) => void;
  onDismiss: (id: string) => void;
}

export function TimelineItem({ event, index, onSelect, onDismiss }: TimelineItemProps) {
  return (
    <div
      className={`act-fade-up group flex items-start gap-4 rounded-2xl px-4 py-4 transition-colors duration-200 hover:bg-white/[0.02] ${
        !event.read ? 'bg-white/[0.01]' : ''
      }`}
      style={{ animationDelay: `${index * 40}ms` }}
    >
      {/* Unread indicator + icon */}
      <div className="relative shrink-0">
        {!event.read && (
          <span className="act-pulse-once absolute -top-1 -left-1 size-2 rounded-full bg-[var(--accent)]" />
        )}
        <div className="flex size-9 items-center justify-center rounded-xl bg-white/[0.04] text-[15px]">
          {CATEGORY_ICONS[event.category] ?? '\u{1F514}'}
        </div>
      </div>

      {/* Content */}
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h4 className="text-[13px] font-medium text-white/80">{event.title}</h4>
            <p className="mt-0.5 text-[12px] leading-[1.5] text-white/35">{event.description}</p>
          </div>
          <span className="shrink-0 text-[11px] text-white/20">
            {' '}
            {formatTimeAgo(event.timestamp)}
          </span>
        </div>

        {/* Actions */}
        <div className="mt-2 flex items-center gap-2">
          {event.actionLabel && (
            <button
              onClick={() => onSelect(event)}
              className="rounded-lg border border-[var(--accent)]/20 bg-[var(--accent)]/10 px-2.5 py-1 text-[11px] font-medium text-[var(--accent)] transition-all duration-200 hover:bg-[var(--accent)]/20"
            >
              {event.actionLabel}
            </button>
          )}
          {!event.read && (
            <button
              onClick={() => onSelect(event)}
              className="rounded-lg px-2.5 py-1 text-[11px] text-white/25 transition-colors duration-200 hover:text-white/40"
            >
              Mark read
            </button>
          )}
          <button
            onClick={() => onDismiss(event.id)}
            className="ml-auto rounded-lg px-2 py-1 text-[11px] text-white/15 opacity-0 transition-all duration-200 group-hover:opacity-100 hover:text-white/30"
          >
            Dismiss
          </button>
        </div>
      </div>
    </div>
  );
}
