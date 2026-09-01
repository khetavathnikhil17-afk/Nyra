export type AuthMode = 'signin' | 'signup';
export type OnboardingStep = 'welcome' | 'profile' | 'style' | 'voice' | 'privacy' | 'complete';

export interface OnboardingData {
  name: string;
  nickname: string;
  pronouns: string;
  timezone: string;
  communication_style: string;
  voice_id: string;
  memory_enabled: boolean;
  cloud_backup: boolean;
  learning_enabled: boolean;
  analytics_enabled: boolean;
}

export const COMMUNICATION_STYLES = [
  { id: 'professional', label: 'Professional', description: 'Clear, direct, and efficient' },
  { id: 'friendly', label: 'Friendly', description: 'Warm, casual, and approachable' },
  { id: 'balanced', label: 'Balanced', description: 'Adapts to the context naturally' },
  { id: 'creative', label: 'Creative', description: 'Expressive, imaginative, and playful' },
  { id: 'technical', label: 'Technical', description: 'Precise, detailed, and thorough' },
] as const;

export const VOICE_OPTIONS = [
  { id: 'aria', name: 'Aria', description: 'Warm, thoughtful, and gently articulate' },
  { id: 'kai', name: 'Kai', description: 'Calm, precise, and quietly confident' },
  { id: 'nova', name: 'Nova', description: 'Energetic, clear, and naturally engaging' },
  { id: 'sage', name: 'Sage', description: 'Deep, measured, and contemplative' },
] as const;

export const TIMEZONES = [
  'UTC-12:00',
  'UTC-11:00',
  'UTC-10:00',
  'UTC-09:00',
  'UTC-08:00',
  'UTC-07:00',
  'UTC-06:00',
  'UTC-05:00',
  'UTC-04:00',
  'UTC-03:00',
  'UTC-02:00',
  'UTC-01:00',
  'UTC+00:00',
  'UTC+01:00',
  'UTC+02:00',
  'UTC+03:00',
  'UTC+04:00',
  'UTC+05:00',
  'UTC+05:30',
  'UTC+06:00',
  'UTC+07:00',
  'UTC+08:00',
  'UTC+09:00',
  'UTC+10:00',
  'UTC+11:00',
  'UTC+12:00',
];
