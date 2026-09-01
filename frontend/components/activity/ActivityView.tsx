'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';
import { useActivity } from '@/hooks/useActivity';
import { ActivityTimeline } from './ActivityTimeline';
import { NotificationDetail } from './NotificationDetail';
import { QuickActions } from './QuickActions';
import { TodaysSummary } from './TodaysSummary';
import { UpcomingReminders } from './UpcomingReminders';

export function ActivityView() {
  const router = useRouter();
  const {
    upcoming,
    today,
    unreadCount,
    searchQuery,
    selectedEvent,
    groupedEvents,
    setSearchQuery,
    selectEvent,
    markAsRead,
    markAllRead,
    dismissEvent,
  } = useActivity();

  const [showSearch, setShowSearch] = useState(false);

  return (
    <div className="flex h-full">
      {/* Main column */}
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-[860px] px-8 py-10">
          {/* Header */}
          <div className="act-fade-up mb-10">
            <div className="flex items-start justify-between">
              <div>
                <button
                  onClick={() => router.push('/dashboard')}
                  className="mb-4 flex items-center gap-1.5 text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/60"
                >
                  <ArrowLeft className="size-3" />
                  Back to Dashboard
                </button>
                <h1 className="font-serif text-[2rem] font-semibold tracking-[-0.02em] text-white/90">
                  Activity
                </h1>
                <p className="mt-1.5 text-[13px] text-white/30">
                  Everything Nyra has noticed, remembered and completed.
                </p>
              </div>
              <div className="flex items-center gap-2">
                {unreadCount > 0 && (
                  <button
                    onClick={markAllRead}
                    className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2 text-[11px] font-medium text-white/30 transition-all duration-200 hover:border-white/[0.10] hover:text-white/50"
                  >
                    Mark all read
                  </button>
                )}
                <button
                  onClick={() => setShowSearch(!showSearch)}
                  className={`flex size-9 items-center justify-center rounded-xl border transition-all duration-200 ${
                    showSearch
                      ? 'border-[var(--accent)]/30 bg-[var(--accent)]/10 text-[var(--accent)]'
                      : 'border-white/[0.06] bg-white/[0.02] text-white/25 hover:text-white/40'
                  }`}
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
                    <circle cx="11" cy="11" r="8" />
                    <path d="M21 21l-4.35-4.35" />
                  </svg>
                </button>
              </div>
            </div>

            {/* Search bar */}
            {showSearch && (
              <div className="act-slide-in mt-4">
                <input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search activities..."
                  autoFocus
                  aria-label="Search activities"
                  className="w-full rounded-xl border border-white/[0.06] bg-white/[0.02] px-4 py-2.5 text-[13px] text-white/60 transition-all duration-[180ms] placeholder:text-white/20 focus:border-[var(--accent)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.08)] focus:outline-none"
                />
              </div>
            )}
          </div>

          {/* Timeline */}
          <div className="act-fade-up" style={{ animationDelay: '60ms' }}>
            <ActivityTimeline
              groups={groupedEvents}
              onSelect={(e) => {
                selectEvent(e);
                if (!e.read) markAsRead(e.id);
              }}
              onDismiss={dismissEvent}
            />
          </div>
        </div>
      </div>

      {/* Right column - hidden on mobile */}
      <div className="hidden w-[320px] shrink-0 overflow-y-auto border-l border-white/[0.04] xl:block">
        <div className="space-y-4 p-5">
          <div className="act-soft-lift" style={{ animationDelay: '100ms' }}>
            <TodaysSummary today={today} />
          </div>
          <div className="act-soft-lift" style={{ animationDelay: '180ms' }}>
            <UpcomingReminders items={upcoming} />
          </div>
          <div className="act-soft-lift" style={{ animationDelay: '260ms' }}>
            <QuickActions />
          </div>
        </div>
      </div>

      {/* Detail panel */}
      {selectedEvent && (
        <NotificationDetail
          event={selectedEvent}
          onClose={() => selectEvent(null)}
          onDismiss={dismissEvent}
        />
      )}
    </div>
  );
}
