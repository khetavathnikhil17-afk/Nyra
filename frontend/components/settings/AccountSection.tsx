'use client';

import { Calendar, CreditCard, Pencil } from 'lucide-react';
import { toast } from 'sonner';
import type { SettingsData } from '@/types/settings';

interface AccountSectionProps {
  account: SettingsData['account'];
}

export function AccountSection({ account }: AccountSectionProps) {
  return (
    <div className="settings-fade-up space-y-5">
      <div className="flex items-start gap-5">
        <div className="flex size-16 items-center justify-center rounded-2xl bg-white/[0.06] text-[1.5rem] font-medium text-white/30">
          {account.name.charAt(0).toUpperCase()}
        </div>
        <div className="flex-1 space-y-1">
          <h3 className="font-serif text-[1.25rem] font-medium text-white/85">{account.name}</h3>
          <p className="text-[13px] text-white/35">{account.email}</p>
          <div className="flex items-center gap-4 pt-1">
            <span className="flex items-center gap-1.5 text-[11px] text-white/25">
              <Calendar className="size-3" />
              Joined {formatDate(account.joined_at)}
            </span>
            <span className="flex items-center gap-1.5 text-[11px] text-white/25">
              <CreditCard className="size-3" />
              {account.subscription}
            </span>
          </div>
        </div>
        <button
          onClick={() => {
            toast('Profile editing coming soon');
          }}
          className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.03] px-3.5 py-2 text-[12px] text-white/50 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:border-white/[0.12] hover:text-white/70"
        >
          <Pencil className="size-3" />
          Edit Profile
        </button>
      </div>
    </div>
  );
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString([], { month: 'long', year: 'numeric' });
  } catch {
    return 'Recently';
  }
}
