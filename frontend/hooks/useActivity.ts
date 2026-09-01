'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiClient } from '@/lib/utils';
import type { ActivityEvent, ActivityState, TodaysLearning, UpcomingItem } from '@/types/activity';

const EMPTY_EVENTS: ActivityEvent[] = [];

const EMPTY_UPCOMING: UpcomingItem[] = [];

const EMPTY_TODAY: TodaysLearning = {
  items: [],
  date: new Date().toISOString().split('T')[0],
};

export function useActivity() {
  const [state, setState] = useState<ActivityState>({
    events: EMPTY_EVENTS,
    upcoming: EMPTY_UPCOMING,
    today: EMPTY_TODAY,
    unreadCount: 0,
    searchQuery: '',
    selectedEvent: null,
  });

  // Try fetching real data
  useEffect(() => {
    const controller = new AbortController();

    const fetchActivity = async () => {
      try {
        const res = await apiClient.get<{ events: ActivityEvent[] }>('/api/v1/activity?limit=50', {
          signal: controller.signal,
        });
        if (res.events?.length) {
          setState((prev) => ({
            ...prev,
            events: res.events,
            unreadCount: res.events.filter((e) => !e.read).length,
          }));
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
      }
    };

    const fetchUpcoming = async () => {
      try {
        const res = await apiClient.get<{ upcoming: UpcomingItem[] }>('/api/v1/activity/upcoming', {
          signal: controller.signal,
        });
        if (res.upcoming?.length) {
          setState((prev) => ({ ...prev, upcoming: res.upcoming }));
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
      }
    };

    fetchActivity();
    fetchUpcoming();

    return () => controller.abort();
  }, []);

  const setSearchQuery = useCallback((query: string) => {
    setState((prev) => ({ ...prev, searchQuery: query }));
  }, []);

  const selectEvent = useCallback((event: ActivityEvent | null) => {
    setState((prev) => ({ ...prev, selectedEvent: event }));
  }, []);

  const markAsRead = useCallback((id: string) => {
    let previousState: ActivityState | null = null;
    setState((prev) => {
      previousState = prev;
      return {
        ...prev,
        events: prev.events.map((e) => (e.id === id ? { ...e, read: true } : e)),
        unreadCount: Math.max(0, prev.unreadCount - 1),
      };
    });
    apiClient.post(`/api/v1/activity/${id}/read`).catch(() => {
      if (previousState) {
        setState(previousState);
      }
    });
  }, []);

  const markAllRead = useCallback(() => {
    setState((prev) => ({
      ...prev,
      events: prev.events.map((e) => ({ ...e, read: true })),
      unreadCount: 0,
    }));
    apiClient.post('/api/v1/activity/read-all').catch(() => {});
  }, []);

  const dismissEvent = useCallback((id: string) => {
    setState((prev) => ({
      ...prev,
      events: prev.events.filter((e) => e.id !== id),
      unreadCount: prev.events.filter((e) => e.id === id && !e.read).length
        ? prev.unreadCount - 1
        : prev.unreadCount,
      selectedEvent: prev.selectedEvent?.id === id ? null : prev.selectedEvent,
    }));
  }, []);

  const filteredEvents = useMemo(() => {
    const q = state.searchQuery.toLowerCase().trim();
    if (!q) return state.events;
    return state.events.filter(
      (e) =>
        e.title.toLowerCase().includes(q) ||
        e.description.toLowerCase().includes(q) ||
        e.category.toLowerCase().includes(q)
    );
  }, [state.events, state.searchQuery]);

  const groupedEvents = useMemo(() => {
    const now = Date.now();
    const groups: { label: string; events: ActivityEvent[] }[] = [];

    const today: ActivityEvent[] = [];
    const yesterday: ActivityEvent[] = [];
    const thisWeek: ActivityEvent[] = [];
    const older: ActivityEvent[] = [];

    filteredEvents.forEach((e) => {
      const diff = now - e.timestamp;
      const day = 1000 * 60 * 60 * 24;
      if (diff < day) today.push(e);
      else if (diff < day * 2) yesterday.push(e);
      else if (diff < day * 7) thisWeek.push(e);
      else older.push(e);
    });

    if (today.length) groups.push({ label: 'Today', events: today });
    if (yesterday.length) groups.push({ label: 'Yesterday', events: yesterday });
    if (thisWeek.length) groups.push({ label: 'This week', events: thisWeek });
    if (older.length) groups.push({ label: 'Older', events: older });

    return groups;
  }, [filteredEvents]);

  return {
    ...state,
    filteredEvents,
    groupedEvents,
    setSearchQuery,
    selectEvent,
    markAsRead,
    markAllRead,
    dismissEvent,
  };
}
