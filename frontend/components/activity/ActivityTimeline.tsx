'use client';

import type { ActivityEvent } from '@/types/activity';
import { TimelineItem } from './TimelineItem';

interface EventGroup {
  label: string;
  events: ActivityEvent[];
}

interface ActivityTimelineProps {
  groups: EventGroup[];
  onSelect: (event: ActivityEvent) => void;
  onDismiss: (id: string) => void;
}

export function ActivityTimeline({ groups, onSelect, onDismiss }: ActivityTimelineProps) {
  if (groups.length === 0) {
    return (
      <div className="empty-fade flex flex-col items-center py-20">
        <div className="mb-4 flex size-14 items-center justify-center rounded-2xl bg-white/[0.03]">
          <span className="text-2xl">{'\u{1F4A5}'}</span>
        </div>
        <h3 className="text-[15px] font-medium text-white/50">You&apos;re all caught up.</h3>
        <p className="mt-1 text-center text-[13px] text-white/25">
          Nyra will let you know when something meaningful happens.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {groups.map((group) => (
        <div key={group.label}>
          <h3 className="mb-2 px-4 text-[10px] font-medium tracking-[0.06em] text-white/20 uppercase">
            {group.label}
          </h3>
          <div className="space-y-0.5">
            {group.events.map((event, i) => (
              <TimelineItem
                key={event.id}
                event={event}
                index={i}
                onSelect={onSelect}
                onDismiss={onDismiss}
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
