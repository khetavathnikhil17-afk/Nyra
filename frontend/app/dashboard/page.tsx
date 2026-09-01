'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Activity, ArrowLeft, Brain, MessageSquare } from 'lucide-react';
import { apiClient } from '@/lib/utils';

interface BrainStatus {
  user: string;
  total_conversations: number;
  total_messages: number;
  status: string;
}

interface Agent {
  id: string;
  title: string;
  message_count: number;
  last_message_at: string | null;
  is_pinned: boolean;
  is_archived: boolean;
}

export default function DashboardPage() {
  const router = useRouter();
  const [brain, setBrain] = useState<BrainStatus | null>(null);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiClient.get<BrainStatus>('/api/v1/brain/status'),
      apiClient.get<{ agents: Agent[] }>('/api/v1/agents'),
    ])
      .then(([b, a]) => {
        setBrain(b);
        setAgents(a.agents);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="border-gold size-5 animate-spin rounded-full border-2 border-t-transparent" />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[960px] space-y-10">
      {/* Header */}
      <div className="space-y-1">
        <button
          onClick={() => router.push('/')}
          className="mb-4 flex items-center gap-1.5 text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/60"
        >
          <ArrowLeft className="size-3" />
          Back to Home
        </button>
        <h1 className="font-serif text-[2rem] leading-[1.15] font-semibold tracking-[-0.025em]">
          Welcome, <span className="gold-text">{brain?.user ?? '—'}</span>
        </h1>
        <p className="text-muted-foreground text-[14px] leading-[1.6]">
          Your AI companion at a glance
        </p>
      </div>

      {/* Stats Grid */}
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          icon={<MessageSquare className="text-gold size-4" />}
          label="Conversations"
          value={brain?.total_conversations ?? 0}
        />
        <StatCard
          icon={<Brain className="text-gold size-4" />}
          label="Messages"
          value={brain?.total_messages ?? 0}
        />
        <StatCard
          icon={<Activity className="text-gold size-4" />}
          label="Status"
          value={brain?.status ?? '—'}
        />
      </div>

      {/* Recent Conversations */}
      <div className="space-y-4">
        <h3 className="font-serif text-[1.125rem] leading-[1.3] font-medium tracking-[-0.015em]">
          Recent Conversations
        </h3>
        {agents.length === 0 ? (
          <div className="glass rounded-2xl p-10 text-center">
            <p className="text-muted-foreground text-[14px] leading-[1.6]">
              No conversations yet. Start one from the Chat page.
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {agents.slice(0, 10).map((a) => (
              <button
                key={a.id}
                onClick={() => router.push('/dashboard/chat')}
                className="glass group flex w-full items-center justify-between rounded-xl px-5 py-4 text-left transition-all duration-200 hover:-translate-y-px focus-visible:ring-2 focus-visible:ring-[var(--nyra)]/50 focus-visible:outline-none"
              >
                <div className="flex items-center gap-4">
                  <div className="bg-gold-muted flex size-9 items-center justify-center rounded-full">
                    <MessageSquare className="text-gold size-3.5" />
                  </div>
                  <div>
                    <div className="text-[14px] leading-[1.4] font-medium">
                      {a.title || 'Untitled'}
                    </div>
                    <div className="text-muted-foreground text-[12px] leading-[1.5]">
                      {a.message_count} messages
                      {a.last_message_at &&
                        ` · ${new Date(a.last_message_at).toLocaleDateString()}`}
                    </div>
                  </div>
                </div>
                {a.is_pinned && (
                  <div className="bg-gold-muted text-gold rounded-full px-2.5 py-0.5 text-[11px] font-medium tracking-[0.03em] uppercase">
                    Pinned
                  </div>
                )}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
}) {
  return (
    <div className="glass rounded-2xl p-5 transition-all duration-200 hover:-translate-y-px">
      <div className="mb-3 flex items-center gap-2">
        {icon}
        <span className="text-muted-foreground text-[11px] font-medium tracking-[0.06em] uppercase">
          {label}
        </span>
      </div>
      <div className="font-serif text-[1.5rem] leading-[1.15] font-semibold tracking-[-0.02em]">
        {value}
      </div>
    </div>
  );
}
