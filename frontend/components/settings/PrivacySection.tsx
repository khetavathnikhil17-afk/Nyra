'use client';

import type { SettingsData } from '@/types/settings';

interface PrivacySectionProps {
  privacy: SettingsData['privacy'];
  onUpdate: (data: Partial<SettingsData['privacy']>) => void;
}

export function PrivacySection({ privacy, onUpdate }: PrivacySectionProps) {
  const items: {
    key: keyof SettingsData['privacy'];
    label: string;
    description: string;
  }[] = [
    {
      key: 'store_conversations',
      label: 'Store conversations',
      description: 'Keep conversation history for context',
    },
    {
      key: 'improve_nyra',
      label: 'Improve Nyra',
      description: 'Help improve responses using anonymized data',
    },
    {
      key: 'anonymous_analytics',
      label: 'Anonymous analytics',
      description: 'Usage patterns without personal data',
    },
    { key: 'cloud_backup', label: 'Cloud backup', description: 'Automatically back up your data' },
    {
      key: 'voice_history',
      label: 'Voice history',
      description: 'Store voice recordings for recognition',
    },
    {
      key: 'biometric_unlock',
      label: 'Biometric unlock',
      description: 'Require fingerprint or face to access',
    },
  ];

  return (
    <div className="settings-fade-up space-y-1">
      {items.map((item) => (
        <div
          key={item.key}
          className="flex items-center justify-between gap-4 rounded-lg px-3 py-3 transition-colors duration-200 hover:bg-white/[0.02]"
        >
          <div className="min-w-0 flex-1">
            <span className="block text-[13px] text-white/55">{item.label}</span>
            <span className="block text-[11px] text-white/20">{item.description}</span>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={privacy[item.key]}
            aria-label={item.label}
            onClick={() => onUpdate({ [item.key]: !privacy[item.key] })}
            className={`toggle-switch ${privacy[item.key] ? 'active' : ''}`}
          >
            <div className="toggle-knob" />
          </button>
        </div>
      ))}
    </div>
  );
}
