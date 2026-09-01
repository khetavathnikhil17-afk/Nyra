'use client';

import { Brain, Calendar, Pin, Trash2, X } from 'lucide-react';
import type { Memory } from '@/types/memory';

interface MemoryDetailPanelProps {
  memory: Memory | null;
  allMemories: Memory[];
  onClose: () => void;
  onTogglePin: (id: string) => void;
  onDelete: (id: string) => void;
}

export function MemoryDetailPanel({
  memory,
  allMemories,
  onClose,
  onTogglePin,
  onDelete,
}: MemoryDetailPanelProps) {
  if (!memory) return null;

  const related = allMemories.filter(
    (m) => m.id !== memory.id && memory.related_ids.includes(m.id)
  );

  return (
    <div className="memory-slide-right h-full w-[340px] shrink-0 overflow-y-auto border-l border-white/[0.04] bg-[#0a0e1a]/60 backdrop-blur-xl">
      <div className="space-y-6 p-5">
        {/* Header */}
        <div className="flex items-start justify-between">
          <h3 className="font-serif text-[1.125rem] font-medium text-white/85">Memory Detail</h3>
          <button
            onClick={onClose}
            aria-label="Close memory detail"
            className="flex size-7 items-center justify-center rounded-lg text-white/30 transition-colors duration-[180ms] hover:bg-white/[0.04] hover:text-white/60"
          >
            <X className="size-4" />
          </button>
        </div>

        {/* Content */}
        <div className="rounded-xl border border-white/[0.04] bg-white/[0.03] px-4 py-3.5">
          <p className="text-[13px] leading-[1.7] text-white/65">{memory.content}</p>
        </div>

        {/* Meta */}
        <div className="space-y-3">
          <MetaRow
            icon={<Calendar className="size-3.5" />}
            label="Learned"
            value={new Date(memory.learned_at).toLocaleDateString([], {
              year: 'numeric',
              month: 'long',
              day: 'numeric',
            })}
          />
          <MetaRow icon={<Brain className="size-3.5" />} label="Source" value={memory.source} />
          <MetaRow
            icon={<Brain className="size-3.5" />}
            label="Confidence"
            value={`${Math.round(memory.confidence * 100)}%`}
          />
          <div className="flex items-center gap-2">
            <span className="text-[11px] text-white/30">Importance</span>
            <div className="flex items-center gap-0.5">
              {Array.from({ length: 5 }).map((_, i) => (
                <div
                  key={i}
                  className={`size-1.5 rounded-full ${
                    i < memory.importance ? 'bg-white/30' : 'bg-white/[0.06]'
                  }`}
                />
              ))}
            </div>
          </div>
          {memory.emotion_tag && (
            <MetaRow
              icon={<Brain className="size-3.5" />}
              label="Emotion"
              value={memory.emotion_tag}
            />
          )}
          {memory.tags.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {memory.tags.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full bg-white/[0.04] px-2 py-0.5 text-[10px] text-white/30"
                >
                  {tag}
                </span>
              ))}
            </div>
          )}
        </div>

        {/* Actions */}
        <div className="space-y-1">
          <ActionButton
            icon={<Pin className="size-3.5" />}
            label={memory.pinned ? 'Unpin' : 'Pin'}
            onClick={() => onTogglePin(memory.id)}
          />
          <ActionButton
            icon={<Trash2 className="size-3.5" />}
            label="Delete"
            onClick={() => onDelete(memory.id)}
            danger
          />
        </div>

        {/* Related Memories */}
        {related.length > 0 && (
          <div>
            <h4 className="mb-2 font-sans text-[11px] font-medium tracking-[0.06em] text-white/25 uppercase">
              Related Memories
            </h4>
            <div className="space-y-1.5">
              {related.slice(0, 3).map((m) => (
                <div
                  key={m.id}
                  className="rounded-lg border border-white/[0.04] bg-white/[0.02] px-3 py-2"
                >
                  <p className="line-clamp-2 text-[11px] leading-[1.5] text-white/35">
                    {m.content}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function MetaRow({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="text-white/25">{icon}</span>
      <span className="text-[11px] text-white/30">{label}</span>
      <span className="text-[11px] text-white/50">{value}</span>
    </div>
  );
}

function ActionButton({
  icon,
  label,
  onClick,
  danger,
}: {
  icon: React.ReactNode;
  label: string;
  onClick: () => void;
  danger?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-[12px] transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] ${
        danger
          ? 'text-white/30 hover:bg-red-500/[0.06] hover:text-red-400/60'
          : 'text-white/35 hover:bg-white/[0.04] hover:text-white/60'
      }`}
    >
      {icon}
      {label}
    </button>
  );
}
