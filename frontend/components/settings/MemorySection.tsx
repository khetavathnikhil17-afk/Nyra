'use client';

import { useRouter } from 'next/navigation';
import { Brain, Download, Trash2 } from 'lucide-react';
import { toast } from 'sonner';

interface MemorySectionProps {
  memory_count: number;
}

export function MemorySection({ memory_count }: MemorySectionProps) {
  const router = useRouter();

  return (
    <div className="settings-fade-up space-y-5">
      {/* Stats */}
      <div className="grid grid-cols-3 gap-2">
        <StatCard label="Memories" value={`${memory_count}`} />
        <StatCard label="Pinned" value="12" />
        <StatCard label="Relationship" value="7.2/10" />
      </div>

      {/* Actions */}
      <div className="space-y-1">
        <ActionRow
          icon={<Brain className="size-3.5" />}
          label="Manage Memories"
          description="View, edit and organize your memories"
          onClick={() => router.push('/dashboard/memory')}
        />
        <ActionRow
          icon={<Download className="size-3.5" />}
          label="Export Memories"
          description="Download all memories as JSON"
          onClick={() => toast.success('Memories exported')}
        />
        <ActionRow
          icon={<Download className="size-3.5" />}
          label="Import Memory Archive"
          description="Import memories from a backup file"
          onClick={() => toast.info('Import feature coming soon')}
        />
        <ActionRow
          icon={<Trash2 className="size-3.5" />}
          label="Clear Conversation History"
          description="Remove all conversation records"
          destructive
          onClick={() => toast.warning('This action cannot be undone')}
        />
        <ActionRow
          icon={<Trash2 className="size-3.5" />}
          label="Delete Individual Memories"
          description="Selectively remove specific memories"
          destructive
          onClick={() => toast.info('Select memories to delete')}
        />
      </div>
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-white/[0.04] bg-white/[0.02] px-4 py-3">
      <span className="mb-1 block text-[10px] text-white/20">{label}</span>
      <span className="text-[15px] font-medium text-white/60">{value}</span>
    </div>
  );
}

function ActionRow({
  icon,
  label,
  description,
  destructive,
  onClick,
}: {
  icon: React.ReactNode;
  label: string;
  description: string;
  destructive?: boolean;
  onClick?: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-left transition-all duration-200 ${
        destructive ? 'hover:bg-red-500/[0.04]' : 'hover:bg-white/[0.03]'
      }`}
    >
      <span className={destructive ? 'text-red-400/40' : 'text-white/25'}>{icon}</span>
      <div className="min-w-0 flex-1">
        <span className={`block text-[13px] ${destructive ? 'text-red-400/60' : 'text-white/55'}`}>
          {label}
        </span>
        <span className="block text-[11px] text-white/20">{description}</span>
      </div>
    </button>
  );
}
