'use client';

import type { SettingsData } from '@/types/settings';

interface NotificationsSectionProps {
  notifications: SettingsData['notifications'];
  onUpdate: (data: Partial<SettingsData['notifications']>) => void;
}

export function NotificationsSection({ notifications, onUpdate }: NotificationsSectionProps) {
  const items: {
    key: keyof SettingsData['notifications'];
    label: string;
    description: string;
  }[] = [
    {
      key: 'conversation_reminders',
      label: 'Conversation reminders',
      description: 'Gentle nudges to continue conversations',
    },
    {
      key: 'project_reminders',
      label: 'Project reminders',
      description: 'Updates on ongoing projects',
    },
    {
      key: 'memory_summaries',
      label: 'Memory summaries',
      description: 'What Nyra learned this week',
    },
    {
      key: 'weekly_insights',
      label: 'Weekly insights',
      description: 'Relationship and usage insights',
    },
    {
      key: 'email_notifications',
      label: 'Email notifications',
      description: 'Receive updates via email',
    },
    {
      key: 'desktop_notifications',
      label: 'Desktop notifications',
      description: 'Browser push notifications',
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
            aria-checked={notifications[item.key]}
            aria-label={item.label}
            onClick={() => onUpdate({ [item.key]: !notifications[item.key] })}
            className={`toggle-switch ${notifications[item.key] ? 'active' : ''}`}
          >
            <div className="toggle-knob" />
          </button>
        </div>
      ))}
    </div>
  );
}
