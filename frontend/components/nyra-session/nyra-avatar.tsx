'use client';

import React from 'react';
import Image from 'next/image';
import { type AgentState } from '@livekit/components-react';
import { cn } from '@/lib/shadcn/utils';

interface NyraAvatarProps {
  state?: AgentState;
  className?: string;
}

const STATE_LABELS: Record<string, string> = {
  initializing: 'Initializing...',
  connecting: 'Connecting...',
  idle: 'Ready',
  listening: 'Listening...',
  thinking: 'Thinking...',
  speaking: 'Speaking...',
};

export function NyraAvatar({ state = 'idle', className }: NyraAvatarProps) {
  const isActive = state === 'speaking' || state === 'listening';
  const isThinking = state === 'thinking';
  const isIdle = state === 'idle';
  const isConnecting = state === 'connecting' || state === 'initializing';

  return (
    <div
      className={cn('nyra-avatar-container relative flex items-center justify-center', className)}
    >
      {/* Outer glow ring */}
      <div
        className={cn(
          'absolute size-[280px] rounded-full border border-[#38bdf8]/10 transition-all duration-1000 md:size-[360px]',
          isActive &&
            'nyra-ring-active border-[#38bdf8]/30 shadow-[0_0_60px_rgba(56,189,248,0.15)]',
          isThinking && 'border-[#38bdf8]/20 shadow-[0_0_40px_rgba(56,189,248,0.1)]',
          isIdle && 'nyra-ring-breathe border-[#38bdf8]/15',
          isConnecting && 'border-white/5'
        )}
      />

      {/* Middle ring */}
      <div
        className={cn(
          'absolute size-[220px] rounded-full border border-[#38bdf8]/15 transition-all duration-700 md:size-[290px]',
          isActive && 'border-[#38bdf8]/25',
          isThinking && 'border-[#38bdf8]/20',
          isIdle && 'border-[#38bdf8]/12',
          isConnecting && 'border-white/5'
        )}
      />

      {/* Inner glow ring */}
      <div
        className={cn(
          'absolute size-[160px] rounded-full border border-[#38bdf8]/20 transition-all duration-500 md:size-[220px]',
          isActive && 'border-[#38bdf8]/35',
          isThinking && 'border-[#38bdf8]/25',
          isIdle && 'border-[#38bdf8]/18',
          isConnecting && 'border-white/5'
        )}
      />

      {/* Avatar image container */}
      <div
        className={cn(
          'relative size-[120px] rounded-full transition-all duration-700 md:size-[160px]',
          'shadow-[0_0_30px_rgba(56,189,248,0.2)]',
          isActive && 'shadow-[0_0_50px_rgba(56,189,248,0.35)]',
          isThinking && 'shadow-[0_0_40px_rgba(56,189,248,0.25)]',
          isIdle && 'nyra-avatar-breathe shadow-[0_0_25px_rgba(56,189,248,0.18)]',
          isConnecting && 'shadow-[0_0_15px_rgba(56,189,248,0.1)]'
        )}
      >
        {/* Glow backdrop */}
        <div
          className={cn(
            'absolute inset-0 rounded-full bg-gradient-to-b from-[#38bdf8]/20 to-[#38bdf8]/5 transition-opacity duration-700',
            isActive ? 'opacity-100' : 'opacity-50',
            isConnecting && 'opacity-20'
          )}
        />

        {/* Avatar image */}
        <Image
          src="/nyra-avatar.jpg"
          alt="Nyra"
          width={160}
          height={160}
          className="relative size-full rounded-full object-cover"
        />

        {/* Listening pulse overlay */}
        {state === 'listening' && (
          <div className="nyra-pulse absolute inset-0 rounded-full border-2 border-[#38bdf8]/40" />
        )}

        {/* Speaking wave overlay */}
        {state === 'speaking' && (
          <div className="absolute inset-0 rounded-full">
            <div className="nyra-wave-1 absolute inset-0 rounded-full border border-[#38bdf8]/30" />
            <div className="nyra-wave-2 absolute inset-0 rounded-full border border-[#38bdf8]/20" />
          </div>
        )}

        {/* Thinking dots overlay */}
        {isThinking && (
          <div className="absolute inset-0 flex items-end justify-center rounded-full bg-black/30 pb-8">
            <div className="flex gap-1.5">
              <div className="nyra-think-dot size-1.5 rounded-full bg-[#38bdf8]" />
              <div
                className="nyra-think-dot size-1.5 rounded-full bg-[#38bdf8]"
                style={{ animationDelay: '0.2s' }}
              />
              <div
                className="nyra-think-dot size-1.5 rounded-full bg-[#38bdf8]"
                style={{ animationDelay: '0.4s' }}
              />
            </div>
          </div>
        )}
      </div>

      {/* State label */}
      <div className="absolute -bottom-8 left-1/2 -translate-x-1/2 whitespace-nowrap">
        <span
          className={cn(
            'text-[12px] font-medium tracking-[0.05em] transition-colors duration-500',
            isActive ? 'text-[#38bdf8]' : 'text-white/40',
            isThinking && 'text-[#38bdf8]/70',
            isIdle && 'text-white/50',
            isConnecting && 'text-white/30'
          )}
        >
          {STATE_LABELS[state] || 'Ready'}
        </span>
      </div>
    </div>
  );
}
