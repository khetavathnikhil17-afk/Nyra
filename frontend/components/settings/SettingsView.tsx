'use client';

import { useRouter } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';
import { Skeleton } from '@/components/ui/Skeleton';
import { useAuth } from '@/hooks/useAuth';
import { useSettings } from '@/hooks/useSettings';
import { AboutSection } from './AboutSection';
import { AccountSection } from './AccountSection';
import { AppearanceSection } from './AppearanceSection';
import { ConversationSection } from './ConversationSection';
import { DeveloperSection } from './DeveloperSection';
import { MemorySection } from './MemorySection';
import { NotificationsSection } from './NotificationsSection';
import { PrivacySection } from './PrivacySection';
import { VoiceSection } from './VoiceSection';
import './settings.css';

export function SettingsView() {
  const router = useRouter();
  const { user } = useAuth();
  const { settings, loading, update, memoryCount } = useSettings();

  if (loading) {
    return (
      <div className="mx-auto max-w-[680px] space-y-12">
        <div className="space-y-2">
          <Skeleton className="h-8 w-32" />
          <Skeleton className="h-4 w-64" />
        </div>
        {[1, 2, 3].map((i) => (
          <div key={i} className="space-y-3">
            <Skeleton className="h-3 w-20" />
            <div className="skeleton h-32 w-full rounded-xl" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[680px] space-y-12">
      {/* Page Header */}
      <div className="space-y-1">
        <button
          onClick={() => router.push('/dashboard')}
          className="mb-4 flex items-center gap-1.5 text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/60"
        >
          <ArrowLeft className="size-3" />
          Back to Dashboard
        </button>
        <h1 className="font-serif text-[2rem] leading-[1.15] font-semibold tracking-[-0.025em]">
          <span className="gold-text">Settings</span>
        </h1>
        <p className="text-[14px] leading-[1.6] text-white/45">
          Personalize your experience with Nyra
        </p>
      </div>

      {/* Sections */}
      <Section title="Account">
        <AccountSection
          account={{
            ...settings.account,
            name: user?.username ?? settings.account.name,
            email: user?.email ?? settings.account.email,
          }}
        />
      </Section>

      <Section title="Appearance">
        <AppearanceSection
          appearance={settings.appearance}
          onUpdate={(data) => update('appearance', data)}
        />
      </Section>

      <Section title="Voice">
        <VoiceSection voice={settings.voice} onUpdate={(data) => update('voice', data)} />
      </Section>

      <Section title="Conversation">
        <ConversationSection
          conversation={settings.conversation}
          onUpdate={(data) => update('conversation', data)}
        />
      </Section>

      <Section title="Memory">
        <MemorySection memory_count={memoryCount} />
      </Section>

      <Section title="Privacy">
        <PrivacySection privacy={settings.privacy} onUpdate={(data) => update('privacy', data)} />
      </Section>

      <Section title="Notifications">
        <NotificationsSection
          notifications={settings.notifications}
          onUpdate={(data) => update('notifications', data)}
        />
      </Section>

      <Section title="Developer">
        <DeveloperSection
          developer={settings.developer}
          onUpdate={(data) => update('developer', data)}
        />
      </Section>

      <Section title="About">
        <AboutSection />
      </Section>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h2 className="mb-4 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
        {title}
      </h2>
      <div className="rounded-xl border border-white/[0.04] bg-white/[0.015] px-5 py-4">
        {children}
      </div>
    </div>
  );
}
