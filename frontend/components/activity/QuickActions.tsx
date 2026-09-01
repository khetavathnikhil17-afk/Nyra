'use client';

import { useRouter } from 'next/navigation';

const ACTIONS = [
  {
    label: 'Start Conversation',
    icon: '\u2728',
    href: '/dashboard/chat',
  },
  {
    label: 'Review Memories',
    icon: '\u{1F9E0}',
    href: '/dashboard/memory',
  },
  {
    label: 'Open Settings',
    icon: '\u2699\uFE0F',
    href: '/dashboard/settings',
  },
  {
    label: 'Start Voice',
    icon: '\u{1F3A4}',
    href: '/dashboard/chat',
  },
];

export function QuickActions() {
  const router = useRouter();

  return (
    <div className="act-soft-lift rounded-2xl border border-white/[0.04] bg-white/[0.02] p-5">
      <h3 className="mb-4 text-[13px] font-medium text-white/60">Quick Actions</h3>
      <div className="grid grid-cols-2 gap-2">
        {ACTIONS.map((action) => (
          <button
            key={action.label}
            onClick={() => router.push(action.href)}
            className="flex items-center gap-2.5 rounded-xl border border-white/[0.04] bg-white/[0.02] px-3.5 py-3 text-left transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:border-white/[0.08] hover:bg-white/[0.04]"
          >
            <span className="text-[14px]">{action.icon}</span>
            <span className="text-[12px] font-medium text-white/40">{action.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
