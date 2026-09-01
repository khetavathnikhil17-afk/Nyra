'use client';

import { useRouter } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';
import { useRelationship } from '@/hooks/useRelationship';
import { Achievements } from './Achievements';
import { AdaptiveSummary } from './AdaptiveSummary';
import { ConversationInsights } from './ConversationInsights';
import { MilestonesTimeline } from './MilestonesTimeline';
import { PersonalityAdaptation } from './PersonalityAdaptation';
import { ProfileHeader } from './ProfileHeader';
import { RelationshipOverview } from './RelationshipOverview';
import './relationship.css';

export function RelationshipView() {
  const router = useRouter();
  const { data, loading } = useRelationship();

  if (loading) {
    return (
      <div className="mx-auto max-w-[720px] space-y-12">
        <div className="skeleton h-32 w-full rounded-2xl" />
        <div className="skeleton h-48 w-full rounded-2xl" />
        <div className="grid grid-cols-2 gap-8">
          <div className="skeleton h-64 rounded-2xl" />
          <div className="skeleton h-64 rounded-2xl" />
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="empty-fade mx-auto max-w-[640px] py-12 text-center">
        <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-2xl bg-white/[0.03]">
          <span className="text-2xl">{'\u2764\uFE0F'}</span>
        </div>
        <p className="text-[15px] font-medium text-white/50">No relationship data yet</p>
        <p className="mt-1 text-[13px] text-white/25">
          Start a conversation and Nyra will begin to understand you.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[720px] space-y-12">
      {/* Back navigation */}
      <button
        onClick={() => router.push('/dashboard')}
        className="flex items-center gap-1.5 text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/60"
      >
        <ArrowLeft className="size-3" />
        Back to Dashboard
      </button>

      {/* Profile Header */}
      <ProfileHeader profile={data.profile} />

      {/* Relationship Overview + Known Through */}
      <RelationshipOverview metrics={data.metrics} known_through={data.known_through} />

      {/* Personality Adaptation */}
      <PersonalityAdaptation traits={data.personality} />

      {/* Adaptive Summary */}
      <AdaptiveSummary summary={data.adaptive_summary} />

      {/* Two-column: Milestones + Insights */}
      <div className="grid grid-cols-1 gap-8 md:grid-cols-2">
        <MilestonesTimeline milestones={data.milestones} />
        <ConversationInsights insights={data.insights} />
      </div>

      {/* Achievements */}
      <Achievements achievements={data.achievements} />
    </div>
  );
}
