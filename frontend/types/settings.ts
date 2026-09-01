export type Theme = 'dark' | 'light' | 'system';
export type AccentColor = 'blue' | 'purple' | 'gold' | 'emerald' | 'rose' | 'cyan';
export type ResponseLength = 'concise' | 'balanced' | 'detailed';
export type MemoryUsage = 'automatic' | 'manual' | 'disabled';
export type AnimationSpeed = 'slow' | 'normal' | 'fast';

export interface Voice {
  id: string;
  name: string;
  description: string;
}

export interface SettingsData {
  account: {
    name: string;
    email: string;
    avatar_url: string | null;
    joined_at: string;
    subscription: string;
  };
  appearance: {
    accent_color: AccentColor;
    theme: Theme;
    background_motion: boolean;
    particle_density: 'low' | 'medium' | 'high';
    animation_speed: AnimationSpeed;
  };
  voice: {
    selected_voice: string;
    speed: number;
    pitch: number;
    expressiveness: number;
    pause_length: number;
    speaking_style: 'natural' | 'formal' | 'casual';
  };
  conversation: {
    response_length: ResponseLength;
    creativity: number;
    technical_depth: number;
    humor: number;
    curiosity: number;
    proactiveness: number;
    memory_usage: MemoryUsage;
  };
  privacy: {
    store_conversations: boolean;
    improve_nyra: boolean;
    anonymous_analytics: boolean;
    cloud_backup: boolean;
    voice_history: boolean;
    biometric_unlock: boolean;
  };
  notifications: {
    conversation_reminders: boolean;
    project_reminders: boolean;
    memory_summaries: boolean;
    weekly_insights: boolean;
    email_notifications: boolean;
    desktop_notifications: boolean;
  };
  developer: {
    enabled: boolean;
    api_endpoint: string;
    model: string;
    latency: string;
    reasoning_mode: boolean;
    memory_cache: boolean;
    tool_status: string;
  };
}

export const AVAILABLE_VOICES: Voice[] = [
  { id: 'aria', name: 'Aria', description: 'Warm, thoughtful, and gently articulate' },
  { id: 'kai', name: 'Kai', description: 'Calm, precise, and quietly confident' },
  { id: 'nova', name: 'Nova', description: 'Energetic, clear, and naturally engaging' },
  { id: 'sage', name: 'Sage', description: 'Deep, measured, and contemplative' },
];

export const ACCENT_COLORS: { id: AccentColor; label: string; color: string }[] = [
  { id: 'blue', label: 'Blue', color: '#5090ff' },
  { id: 'purple', label: 'Purple', color: '#8b7cf8' },
  { id: 'gold', label: 'Gold', color: '#d4af37' },
  { id: 'emerald', label: 'Emerald', color: '#34d399' },
  { id: 'rose', label: 'Rose', color: '#f472b6' },
  { id: 'cyan', label: 'Cyan', color: '#22d3ee' },
];
