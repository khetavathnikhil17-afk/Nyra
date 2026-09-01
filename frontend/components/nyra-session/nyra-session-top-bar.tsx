'use client';

import React from 'react';
import { ArrowLeft } from 'lucide-react';
import { type AgentState } from '@livekit/components-react';
import { cn } from '@/lib/shadcn/utils';

interface NyraSessionTopBarProps {
  state?: AgentState;
  onNavigateHome: () => void;
  className?: string;
}

const STATUS_CONFIG: Record<string, { label: string; color: string; dotClass: string }> = {
  initializing: {
    label: 'Initializing',
    color: 'text-yellow-400/70',
    dotClass: 'bg-yellow-400/60',
  },
  connecting: { label: 'Connecting', color: 'text-yellow-400/70', dotClass: 'bg-yellow-400/60' },
  idle: { label: 'Connected', color: 'text-emerald-400/70', dotClass: 'bg-emerald-400/60' },
  listening: { label: 'Listening', color: 'text-[#38bdf8]/80', dotClass: 'bg-[#38bdf8]/70' },
  thinking: { label: 'Processing', color: 'text-[#38bdf8]/70', dotClass: 'bg-[#38bdf8]/60' },
  speaking: { label: 'Speaking', color: 'text-[#38bdf8]', dotClass: 'bg-[#38bdf8]' },
  ended: { label: 'Ended', color: 'text-white/40', dotClass: 'bg-white/30' },
  disconnected: { label: 'Disconnected', color: 'text-red-400/70', dotClass: 'bg-red-400/60' },
  reconnecting: {
    label: 'Reconnecting',
    color: 'text-yellow-400/70',
    dotClass: 'bg-yellow-400/60',
  },
};

export function NyraSessionTopBar({
  state = 'idle',
  onNavigateHome,
  className,
}: NyraSessionTopBarProps) {
  const status = STATUS_CONFIG[state] || STATUS_CONFIG.idle;
  const isLive = state === 'listening' || state === 'speaking' || state === 'thinking';

  return (
    <header
      className={cn(
        'pointer-events-auto relative z-50 flex items-center justify-between px-5 py-3 md:px-8 md:py-4',
        className
      )}
    >
      {/* Left: Back button + Logo */}
      <div className="flex items-center gap-4">
        {/* Back button */}
        <button
          type="button"
          onClick={onNavigateHome}
          className="nyra-back-btn group flex items-center gap-2 rounded-full border border-white/[0.06] bg-white/[0.03] px-3 py-1.5 text-[12px] text-white/50 backdrop-blur-md transition-all duration-200 hover:border-[#38bdf8]/30 hover:bg-white/[0.06] hover:text-white/80 focus-visible:ring-2 focus-visible:ring-[#38bdf8]/50 focus-visible:outline-none"
        >
          <ArrowLeft className="size-3.5 transition-transform duration-200 group-hover:-translate-x-0.5" />
          <span>Home</span>
        </button>

        {/* Nyra logo */}
        <div className="flex items-center gap-2.5">
          <div className="flex size-7 items-center justify-center rounded-full border border-[#38bdf8]/30 bg-[#38bdf8]/10">
            <span className="text-[10px] font-bold text-[#38bdf8]">N</span>
          </div>
          <span className="font-serif text-[14px] font-semibold tracking-[-0.01em] text-white/90">
            Nyra
          </span>
        </div>
      </div>

      {/* Center: Mode indicator */}
      <div className="absolute top-1/2 left-1/2 hidden -translate-x-1/2 -translate-y-1/2 md:block">
        <div className="flex items-center gap-2 rounded-full border border-white/[0.06] bg-white/[0.03] px-3 py-1 backdrop-blur-md">
          <span className="text-[11px] font-medium tracking-[0.06em] text-white/40 uppercase">
            Voice
          </span>
        </div>
      </div>

      {/* Right: Status */}
      <div className="flex items-center gap-2">
        <div className="flex items-center gap-1.5">
          <span
            className={cn(
              'size-1.5 rounded-full transition-colors duration-500',
              status.dotClass,
              isLive && 'nyra-status-pulse'
            )}
          />
          <span
            className={cn(
              'text-[11px] font-medium tracking-wide transition-colors duration-500',
              status.color
            )}
          >
            {status.label}
          </span>
        </div>
      </div>
    </header>
  );
}
