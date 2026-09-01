'use client';

import { Calendar, MessageCircle, Sparkles } from 'lucide-react';
import type { UserProfile } from '@/types/relationship';

interface ProfileHeaderProps {
  profile: UserProfile;
}

export function ProfileHeader({ profile }: ProfileHeaderProps) {
  return (
    <div className="rel-fade-up flex items-start gap-6">
      {/* Avatar */}
      <div className="relative">
        <div className="flex size-20 items-center justify-center rounded-2xl bg-white/[0.06] text-[2rem] font-medium text-white/30">
          {profile.name.charAt(0).toUpperCase()}
        </div>
        <div className="absolute -right-1 -bottom-1 size-4 rounded-full border-2 border-[#060b18] bg-emerald-500/70" />
      </div>

      {/* Info */}
      <div className="flex-1 space-y-3">
        <div>
          <h1 className="font-serif text-[2rem] leading-[1.15] font-semibold tracking-[-0.025em] text-white/90">
            {profile.name}
          </h1>
          <p className="mt-1 text-[13px] text-white/35">{profile.relationship_level}</p>
        </div>

        <div className="flex items-center gap-5">
          <Meta
            icon={<Calendar className="size-3.5" />}
            label="Joined"
            value={formatDate(profile.joined_at)}
          />
          <Meta
            icon={<MessageCircle className="size-3.5" />}
            label="Conversations"
            value={`${profile.conversation_count}`}
          />
          <Meta
            icon={<Sparkles className="size-3.5" />}
            label="Memories"
            value={`${profile.memory_count}`}
          />
        </div>
      </div>
    </div>
  );
}

function Meta({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="text-white/20">{icon}</span>
      <span className="text-[11px] text-white/25">{label}</span>
      <span className="text-[12px] text-white/50">{value}</span>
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
