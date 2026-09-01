'use client';

import { useCallback, useEffect, useState } from 'react';
import { apiClient } from '@/lib/utils';
import type {
  AccentColor,
  AnimationSpeed,
  MemoryUsage,
  ResponseLength,
  SettingsData,
  Theme,
} from '@/types/settings';

const DEFAULT_SETTINGS: SettingsData = {
  account: {
    name: 'User',
    email: '',
    avatar_url: null,
    joined_at: new Date().toISOString(),
    subscription: 'Free',
  },
  appearance: {
    accent_color: 'blue',
    theme: 'dark',
    background_motion: true,
    particle_density: 'medium',
    animation_speed: 'normal',
  },
  voice: {
    selected_voice: 'aria',
    speed: 1,
    pitch: 1,
    expressiveness: 0.7,
    pause_length: 0.5,
    speaking_style: 'natural',
  },
  conversation: {
    response_length: 'balanced',
    creativity: 0.7,
    technical_depth: 0.8,
    humor: 0.4,
    curiosity: 0.6,
    proactiveness: 0.5,
    memory_usage: 'automatic',
  },
  privacy: {
    store_conversations: true,
    improve_nyra: true,
    anonymous_analytics: false,
    cloud_backup: true,
    voice_history: false,
    biometric_unlock: false,
  },
  notifications: {
    conversation_reminders: true,
    project_reminders: true,
    memory_summaries: false,
    weekly_insights: true,
    email_notifications: false,
    desktop_notifications: true,
  },
  developer: {
    enabled: false,
    api_endpoint: 'http://localhost:8000',
    model: 'nyra-v1',
    latency: '120ms',
    reasoning_mode: true,
    memory_cache: true,
    tool_status: 'All systems operational',
  },
};

export function useSettings() {
  const [settings, setSettings] = useState<SettingsData>(DEFAULT_SETTINGS);
  const [loading, setLoading] = useState(true);
  const [memoryCount, setMemoryCount] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    const fetchSettings = async () => {
      setLoading(true);
      try {
        const [profileRes, ctxRes] = await Promise.all([
          apiClient
            .get<Record<string, unknown>>('/api/v1/personality/profile', {
              signal: controller.signal,
            })
            .catch(() => null),
          apiClient
            .get<Record<string, unknown>>('/api/v1/brain/context', {
              signal: controller.signal,
            })
            .catch(() => null),
        ]);

        const p = profileRes as {
          profile?: { display_name?: string; avatar_url?: string; created_at?: string };
          settings?: { personality_mode?: string; voice_enabled?: boolean; theme?: string };
        };
        const ctx = ctxRes as { total_memories?: number; relationship_score?: number };

        if (ctx?.total_memories !== undefined) {
          setMemoryCount(ctx.total_memories);
        }

        setSettings((prev) => ({
          ...prev,
          account: {
            ...prev.account,
            name: p?.profile?.display_name ?? prev.account.name,
            avatar_url: p?.profile?.avatar_url ?? null,
            joined_at: p?.profile?.created_at ?? prev.account.joined_at,
          },
          appearance: {
            ...prev.appearance,
            theme: (p?.settings?.theme as Theme) ?? prev.appearance.theme,
          },
        }));
      } catch {
        // use defaults
      } finally {
        setLoading(false);
      }
    };

    fetchSettings();

    return () => controller.abort();
  }, []);

  const update = useCallback(
    <K extends keyof SettingsData>(section: K, data: Partial<SettingsData[K]>) => {
      setSettings((prev) => ({
        ...prev,
        [section]: { ...prev[section], ...data },
      }));
    },
    []
  );

  return { settings, loading, update, memoryCount };
}
