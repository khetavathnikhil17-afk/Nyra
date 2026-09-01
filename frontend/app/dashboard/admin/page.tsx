'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  Activity,
  ArrowLeft,
  Clock,
  Cpu,
  MemoryStick,
  MessageSquare,
  Shield,
  Users,
} from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { apiClient } from '@/lib/utils';

interface HealthData {
  status: string;
  timestamp: string;
  database: string;
}

interface MetricsData {
  users: { total: number; active: number };
  conversations: { total: number };
  files: { total: number };
  notifications: { total: number };
  background_jobs: { pending: number };
}

interface DiagnosticsData {
  system?: {
    cpu_percent?: number;
    memory?: { percent?: number; used_mb?: number; total_mb?: number };
    threads?: number;
    uptime_seconds?: number;
  };
}

export default function AdminPage() {
  const router = useRouter();
  const { user } = useAuth();
  const [health, setHealth] = useState<HealthData | null>(null);
  const [metrics, setMetrics] = useState<MetricsData | null>(null);
  const [diagnostics, setDiagnostics] = useState<DiagnosticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (user && !user.is_admin) {
      router.push('/dashboard');
      return;
    }

    Promise.all([
      apiClient.get<HealthData>('/admin/health'),
      apiClient.get<MetricsData>('/admin/metrics'),
      apiClient.get<DiagnosticsData>('/admin/diagnostics'),
    ])
      .then(([h, m, d]) => {
        setHealth(h);
        setMetrics(m);
        setDiagnostics(d);
      })
      .catch((err) => {
        setError(err?.message || 'Failed to load admin data');
      })
      .finally(() => setLoading(false));
  }, [user, router]);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="border-gold size-5 animate-spin rounded-full border-2 border-t-transparent" />
      </div>
    );
  }
  if (error) {
    return (
      <div className="mx-auto max-w-[960px] space-y-6">
        <button
          type="button"
          onClick={() => router.push('/dashboard')}
          className="flex items-center gap-1.5 text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/60"
        >
          <ArrowLeft className="size-3" />
          Back to Dashboard
        </button>
        <div className="glass rounded-2xl p-12 text-center">
          <p className="text-destructive text-[14px]">{error}</p>
          <button type="button" onClick={() => router.push('/dashboard')} className="btn-gold mt-6">
            Return to Dashboard
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[960px] space-y-10">
      {/* Header */}
      <div className="space-y-1">
        <button
          type="button"
          onClick={() => router.push('/dashboard')}
          className="mb-4 flex items-center gap-1.5 text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/60"
        >
          <ArrowLeft className="size-3" />
          Back to Dashboard
        </button>
        <h1 className="font-serif text-[2rem] leading-[1.15] font-semibold tracking-[-0.025em]">
          <span className="gold-text">Admin</span>
        </h1>
        <p className="text-muted-foreground text-[14px] leading-[1.6]">
          System health and platform overview
        </p>
      </div>

      {/* Health */}
      <Section icon={<Shield className="text-gold size-4" />} title="System Health">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatusCard
            label="Status"
            value={health?.status ?? '—'}
            accent={health?.status === 'healthy'}
          />
          <StatusCard label="Database" value={health?.database ?? '—'} />
          <StatusCard
            label="Uptime"
            value={
              diagnostics?.system?.uptime_seconds
                ? `${Math.floor(diagnostics.system.uptime_seconds / 60)}m`
                : '—'
            }
          />
        </div>
      </Section>

      {/* System */}
      <Section icon={<Cpu className="text-gold size-4" />} title="Resources">
        <div className="grid gap-4 sm:grid-cols-4">
          <MetricCard
            icon={<Cpu className="text-gold size-3.5" />}
            label="CPU"
            value={
              diagnostics?.system?.cpu_percent != null ? `${diagnostics.system.cpu_percent}%` : '—'
            }
          />
          <MetricCard
            icon={<MemoryStick className="text-gold size-3.5" />}
            label="Memory"
            value={
              diagnostics?.system?.memory?.used_mb != null
                ? `${diagnostics.system.memory.used_mb}MB`
                : '—'
            }
          />
          <MetricCard
            icon={<Activity className="text-gold size-3.5" />}
            label="Memory %"
            value={
              diagnostics?.system?.memory?.percent != null
                ? `${diagnostics.system.memory.percent}%`
                : '—'
            }
          />
          <MetricCard
            icon={<Clock className="text-gold size-3.5" />}
            label="Threads"
            value={diagnostics?.system?.threads ?? '—'}
          />
        </div>
      </Section>

      {/* Platform */}
      <Section icon={<Users className="text-gold size-4" />} title="Platform">
        <div className="grid gap-4 sm:grid-cols-4">
          <MetricCard
            icon={<Users className="text-gold size-3.5" />}
            label="Users"
            value={metrics?.users?.total ?? 0}
          />
          <MetricCard
            icon={<Activity className="text-gold size-3.5" />}
            label="Active"
            value={metrics?.users?.active ?? 0}
          />
          <MetricCard
            icon={<MessageSquare className="text-gold size-3.5" />}
            label="Conversations"
            value={metrics?.conversations?.total ?? 0}
          />
          <MetricCard
            icon={<Clock className="text-gold size-3.5" />}
            label="Pending Jobs"
            value={metrics?.background_jobs?.pending ?? 0}
          />
        </div>
      </Section>
    </div>
  );
}

function Section({
  icon,
  title,
  children,
}: {
  icon: React.ReactNode;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        {icon}
        <h3 className="font-serif text-[1.125rem] leading-[1.3] font-medium tracking-[-0.015em]">
          {title}
        </h3>
      </div>
      {children}
    </div>
  );
}

function StatusCard({ label, value, accent }: { label: string; value: string; accent?: boolean }) {
  return (
    <div className="glass rounded-xl p-4">
      <div className="text-muted-foreground mb-1 text-[11px] font-medium tracking-[0.06em] uppercase">
        {label}
      </div>
      <div className={`text-[14px] leading-[1.5] font-medium ${accent ? 'text-green-500' : ''}`}>
        {value}
      </div>
    </div>
  );
}

function MetricCard({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
}) {
  return (
    <div className="glass rounded-xl p-4 transition-all duration-200 hover:-translate-y-px">
      <div className="mb-2 flex items-center gap-1.5">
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
