'use client';

import { toast } from 'sonner';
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

const CATEGORY_LABELS: Record<string, string> = {
  memory: 'Memory',
  conversation: 'Conversation',
  voice: 'Voice',
  project: 'Project',
  goal: 'Goal',
  learning: 'Learning',
  relationship: 'Relationship',
  system: 'System',
  security: 'Security',
};

interface NotificationDetailProps {
  event: ActivityEvent;
  onClose: () => void;
  onDismiss: (id: string) => void;
}

export function NotificationDetail({ event, onClose, onDismiss }: NotificationDetailProps) {
  return (
    <div className="act-slide-in fixed top-0 right-0 z-50 flex h-full w-full max-w-[400px] flex-col border-l border-white/[0.04] bg-[#0d1117]/98 backdrop-blur-xl">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-white/[0.04] px-6 py-5">
        <div className="flex items-center gap-2.5">
          <span className="text-[16px]">{CATEGORY_ICONS[event.category] ?? '\u{1F514}'}</span>
          <span className="text-[11px] text-white/25">
            {CATEGORY_LABELS[event.category] ?? event.category}
          </span>
        </div>
        <button
          onClick={onClose}
          aria-label="Close notification"
          className="flex size-7 items-center justify-center rounded-lg text-white/20 transition-colors duration-[180ms] hover:bg-white/[0.04] hover:text-white/40"
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M18 6 6 18" />
            <path d="m6 6 12 12" />
          </svg>
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto px-6 py-6">
        <h2 className="text-[16px] font-medium text-white/80">{event.title}</h2>
        <p className="mt-2 text-[13px] leading-[1.7] text-white/35">{event.description}</p>

        <div className="mt-6 space-y-4">
          {/* Timestamp */}
          <div>
            <p className="text-[10px] tracking-[0.06em] text-white/15 uppercase">When</p>
            <p className="mt-1 text-[12px] text-white/40">{formatTimeAgo(event.timestamp)}</p>
          </div>

          {/* Priority */}
          <div>
            <p className="text-[10px] tracking-[0.06em] text-white/15 uppercase">Priority</p>
            <p className="mt-1 text-[12px] text-white/40 capitalize">{event.priority}</p>
          </div>

          {/* Related conversation */}
          {event.relatedConversationId && (
            <div>
              <p className="text-[10px] tracking-[0.06em] text-white/15 uppercase">
                Related conversation
              </p>
              <button
                onClick={() => {
                  window.location.href = '/dashboard/chat';
                }}
                className="mt-1 text-[12px] text-[var(--accent)]/70 transition-colors duration-200 hover:text-[var(--accent)]"
              >
                View conversation
              </button>
            </div>
          )}

          {/* Related memories */}
          {event.relatedMemoryIds && event.relatedMemoryIds.length > 0 && (
            <div>
              <p className="text-[10px] tracking-[0.06em] text-white/15 uppercase">
                Related memories
              </p>
              <button
                onClick={() => {
                  window.location.href = '/dashboard/memory';
                }}
                className="mt-1 text-[12px] text-[var(--accent)]/70 transition-colors duration-200 hover:text-[var(--accent)]"
              >
                {event.relatedMemoryIds.length} memor
                {event.relatedMemoryIds.length === 1 ? 'y' : 'ies'}
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Footer actions */}
      <div className="border-t border-white/[0.04] px-6 py-4">
        <div className="flex items-center gap-2">
          {event.actionLabel && (
            <button
              onClick={() => {
                toast.success('Action completed');
              }}
              className="rounded-xl bg-[var(--accent)]/15 px-4 py-2 text-[12px] font-medium text-[var(--accent)] transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-[var(--accent)]/25"
            >
              {event.actionLabel}
            </button>
          )}
          <button
            onClick={() => {
              onDismiss(event.id);
              onClose();
            }}
            className="rounded-xl border border-white/[0.06] px-4 py-2 text-[12px] text-white/30 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-white/[0.03] hover:text-white/50"
          >
            Dismiss
          </button>
        </div>
      </div>
    </div>
  );
}
