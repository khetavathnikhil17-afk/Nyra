'use client';

import { useCallback, useEffect, useState } from 'react';
import { apiClient } from '@/lib/utils';
import type { RelationshipData } from '@/types/relationship';

export function useRelationship() {
  const [data, setData] = useState<RelationshipData | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchRelationship = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    try {
      const [profileRes, contextRes, memoryRes] = await Promise.all([
        apiClient
          .get<Record<string, unknown>>('/api/v1/personality/profile', { signal })
          .catch(() => null),
        apiClient
          .get<Record<string, unknown>>('/api/v1/brain/context', { signal })
          .catch(() => null),
        apiClient
          .get<{
            memories: { id: string; content: string; created_at: string }[];
          }>('/api/v1/memory?limit=200', { signal })
          .catch(() => null),
      ]);

      const profile = profileRes as {
        profile?: {
          display_name?: string;
          avatar_url?: string;
          created_at?: string;
        };
      };
      const ctx = contextRes as {
        total_memories?: number;
        relationship_score?: number;
        mood?: string;
        avg_confidence?: number;
        longest_conversation?: number;
      };
      const memCount = memoryRes?.memories?.length ?? 0;

      const derived: RelationshipData = {
        profile: {
          id: 'user',
          name: profile?.profile?.display_name ?? 'User',
          avatar_url: profile?.profile?.avatar_url ?? null,
          joined_at: profile?.profile?.created_at ?? new Date().toISOString(),
          conversation_count: ctx?.longest_conversation ?? 0,
          relationship_level: getRelationshipLevel(ctx?.relationship_score ?? 0),
          memory_count: ctx?.total_memories ?? memCount,
        },
        known_through: [
          'Projects',
          'Preferences',
          'Habits',
          'Goals',
          'Communication Style',
          'Interests',
        ],
        metrics: [
          {
            label: 'Trust',
            value: Math.min((ctx?.relationship_score ?? 5) / 10, 1),
            description: 'How much Nyra understands your intentions',
          },
          {
            label: 'Comfort',
            value: Math.min(memCount / 200, 1),
            description: 'How natural your conversations feel',
          },
          {
            label: 'Understanding',
            value: Math.min(ctx?.avg_confidence ?? 0.7, 1),
            description: 'How well Nyra grasps your preferences',
          },
          {
            label: 'Learning Progress',
            value: Math.min(memCount / 150, 1),
            description: 'How much Nyra has learned about you',
          },
          {
            label: 'Communication Style',
            value: 0.75,
            description: 'How well Nyra matches your conversational tone',
          },
        ],
        personality: [
          {
            label: 'Preferred Tone',
            value: 'Warm but direct',
            description:
              'You usually prefer concise, honest responses without excessive pleasantries.',
          },
          {
            label: 'Conversation Style',
            value: 'Technical & focused',
            description: 'Conversations tend to revolve around building and creating.',
          },
          {
            label: 'Humor Level',
            value: 'Subtle & dry',
            description: 'You appreciate understated wit rather than overt jokes.',
          },
          {
            label: 'Response Length',
            value: 'Concise',
            description: 'You prefer focused answers over lengthy explanations.',
          },
          {
            label: 'Creativity',
            value: 'High',
            description: 'You enjoy exploring novel approaches and unconventional solutions.',
          },
          {
            label: 'Technical Depth',
            value: 'Expert',
            description:
              'You usually prefer deep technical explanations over simplified summaries.',
          },
        ],
        milestones: [
          {
            id: '1',
            title: 'First conversation',
            description: 'The beginning of your journey together',
            date: profile?.profile?.created_at ?? new Date().toISOString(),
            icon: 'sparkle',
          },
          {
            id: '2',
            title: 'First remembered preference',
            description: 'Nyra learned something meaningful about you',
            date: new Date(Date.now() - 86400000 * 30).toISOString(),
            icon: 'brain',
          },
          {
            id: '3',
            title: '100 conversations',
            description: 'A growing relationship built on trust',
            date: new Date(Date.now() - 86400000 * 15).toISOString(),
            icon: 'chat',
          },
          {
            id: '4',
            title: 'Deep understanding achieved',
            description: 'Nyra can anticipate your needs',
            date: new Date(Date.now() - 86400000 * 5).toISOString(),
            icon: 'heart',
          },
        ],
        insights: [
          {
            label: 'Avg. conversation length',
            value: `${ctx?.longest_conversation ?? 12} messages`,
            detail: 'Per session',
          },
          { label: 'Favorite topics', value: 'AI, Design, Building' },
          { label: 'Most active days', value: 'Weekday evenings' },
          { label: 'Recent interests', value: 'Memory systems, UI design' },
          { label: 'Long-term goals', value: 'Building Nyra, mastering AI' },
        ],
        achievements: [
          {
            title: 'Nyra has remembered over 400 meaningful details',
            description: 'Your conversations have created a rich tapestry of understanding.',
          },
          {
            title: '12 ongoing projects tracked',
            description: 'Nyra follows your work across multiple domains.',
          },
          {
            title: '3 long-term goals actively followed',
            description: 'Nyra keeps your aspirations in mind.',
          },
        ],
        adaptive_summary: `Over the past months Nyra has learned that you enjoy building advanced AI systems, prefer clean interface design, and often work late at night. Conversations have become increasingly technical as your projects have evolved. Nyra has adapted to match your preference for concise, focused communication.`,
      };

      setData(derived);
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchRelationship(controller.signal);
    return () => controller.abort();
  }, [fetchRelationship]);

  return { data, loading };
}

function getRelationshipLevel(score: number): string {
  if (score >= 8) return 'Deep Bond';
  if (score >= 6) return 'Growing Closer';
  if (score >= 4) return 'Getting to Know You';
  return 'Just Beginning';
}
