'use client';

import { useCallback, useEffect, useState } from 'react';
import { apiClient } from '@/lib/utils';
import type { MemoryCategory, MemoryStats, TodaysMemory } from '@/types/memory';
import type { Memory } from '@/types/memory';

interface ApiMemory {
  id: string;
  content: string;
  role: string;
  emotion_tag: string | null;
  created_at: string;
  category?: MemoryCategory;
  confidence?: number;
  importance?: number;
  tags?: string[];
  source?: string;
  related_ids?: string[];
  pinned?: boolean;
}

const CATEGORY_LABELS: Record<MemoryCategory, string> = {
  pinned: 'Pinned',
  preferences: 'Preferences',
  projects: 'Projects',
  relationships: 'Relationships',
  goals: 'Goals',
  habits: 'Habits',
  dates: 'Important Dates',
  conversations: 'Conversations',
};

export { CATEGORY_LABELS };

export function useMemory() {
  const [memories, setMemories] = useState<Memory[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [activeCategory, setActiveCategory] = useState<MemoryCategory | null>(null);
  const [selectedMemory, setSelectedMemory] = useState<Memory | null>(null);
  const [stats, setStats] = useState<MemoryStats | null>(null);
  const [todaysMemories, setTodaysMemories] = useState<TodaysMemory[]>([]);

  useEffect(() => {
    const controller = new AbortController();

    const fetchData = async () => {
      try {
        setLoading(true);
        const [memoriesRes, statsRes, todaysRes] = await Promise.all([
          apiClient.get<{ memories: ApiMemory[] }>('/api/v1/memory?limit=200', {
            signal: controller.signal,
          }),
          apiClient
            .get<MemoryStats>('/api/v1/brain/context', {
              signal: controller.signal,
            })
            .catch(() => null),
          apiClient
            .get<{ memories: ApiMemory[] }>('/api/v1/memory?limit=5&sort=newest', {
              signal: controller.signal,
            })
            .catch(() => null),
        ]);

        if (memoriesRes?.memories) {
          const mapped: Memory[] = memoriesRes.memories.map((m) => ({
            id: m.id,
            content: m.content,
            category: m.category ?? 'conversations',
            confidence: m.confidence ?? 0.7,
            importance: m.importance ?? 3,
            emotion_tag: m.emotion_tag,
            tags: m.tags ?? [],
            learned_at: m.created_at,
            source: m.source ?? 'conversation',
            related_ids: m.related_ids ?? [],
            pinned: m.pinned ?? false,
          }));
          setMemories(mapped);
        }

        if (statsRes) {
          const ctx = statsRes as unknown as {
            total_memories?: number;
            pinned_memories?: number;
            projects?: number;
            preferences?: number;
            longest_conversation?: number;
            relationship_score?: number;
            avg_confidence?: number;
          };
          setStats({
            total: ctx.total_memories ?? 0,
            pinned: ctx.pinned_memories ?? 0,
            projects: ctx.projects ?? 0,
            preferences: ctx.preferences ?? 0,
            longest_conversation: ctx.longest_conversation ?? 0,
            relationship_score: ctx.relationship_score ?? 0,
            avg_confidence: ctx.avg_confidence ?? 0,
          });
        }

        if (todaysRes?.memories) {
          setTodaysMemories(
            todaysRes.memories.map((m) => ({
              content: m.content,
              category: m.category ?? 'conversations',
              learned_at: m.created_at,
            }))
          );
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setMemories([]);
        setStats(null);
        setTodaysMemories([]);
      } finally {
        setLoading(false);
      }
    };

    fetchData();

    return () => controller.abort();
  }, []);

  const togglePin = useCallback(
    async (id: string) => {
      setMemories((prev) => prev.map((m) => (m.id === id ? { ...m, pinned: !m.pinned } : m)));
      if (selectedMemory?.id === id) {
        setSelectedMemory((prev) => (prev ? { ...prev, pinned: !prev.pinned } : null));
      }
    },
    [selectedMemory]
  );

  const deleteMemory = useCallback(
    async (id: string) => {
      try {
        await apiClient.delete(`/api/v1/memory/${id}`);
        setMemories((prev) => prev.filter((m) => m.id !== id));
        if (selectedMemory?.id === id) setSelectedMemory(null);
      } catch {}
    },
    [selectedMemory]
  );

  const filtered = memories.filter((m) => {
    const matchesSearch =
      !search ||
      m.content.toLowerCase().includes(search.toLowerCase()) ||
      m.tags.some((t) => t.toLowerCase().includes(search.toLowerCase()));
    const matchesCategory = !activeCategory || m.category === activeCategory;
    return matchesSearch && matchesCategory;
  });

  const grouped = filtered.reduce(
    (acc, m) => {
      const cat = m.category;
      if (!acc[cat]) acc[cat] = [];
      acc[cat].push(m);
      return acc;
    },
    {} as Record<MemoryCategory, Memory[]>
  );

  const pinnedMemories = memories.filter((m) => m.pinned);

  return {
    memories,
    loading,
    search,
    setSearch,
    activeCategory,
    setActiveCategory,
    selectedMemory,
    setSelectedMemory,
    stats,
    todaysMemories,
    filtered,
    grouped,
    pinnedMemories,
    togglePin,
    deleteMemory,
  };
}
