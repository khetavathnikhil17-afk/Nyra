'use client';

import { MicOff } from 'lucide-react';
import type { VoiceState } from '@/types/chat';

interface VoiceModeProps {
  voiceState: VoiceState;
  transcript: string;
  onStop: () => void;
}

const WAVE_BARS = 24;

export function VoiceMode({ voiceState, transcript, onStop }: VoiceModeProps) {
  const isActive = voiceState !== 'idle';

  if (!isActive) return null;

  return (
    <div className="fade-up border-t border-white/[0.04] bg-[#0a0e1a]/80 px-6 py-8 backdrop-blur-xl">
      <div className="mx-auto max-w-[520px] text-center">
        <div className="mb-6 flex justify-center">
          <div className="relative">
            <div className="flex size-16 items-center justify-center rounded-full bg-white/[0.06]">
              <div className="flex size-10 items-center justify-center rounded-full bg-white/[0.04]">
                <div className="size-5 rounded-full bg-white/[0.08]" />
              </div>
            </div>
            {voiceState === 'listening' && (
              <div className="absolute inset-0 animate-ping rounded-full border border-white/[0.08]" />
            )}
          </div>
        </div>

        <div className="mb-5 flex items-end justify-center gap-[3px]">
          {Array.from({ length: WAVE_BARS }).map((_, i) => (
            <div
              key={i}
              className="waveform-bar w-[2px] rounded-full bg-white/30"
              style={{
                height: `${12 + Math.sin(i * 0.5) * 8}px`,
                animationDelay: `${i * 0.06}s`,
                animationDuration: `${0.8 + (i % 6) * 0.1}s`,
                animationPlayState: voiceState === 'listening' ? 'running' : 'paused',
              }}
            />
          ))}
        </div>

        <p className="mb-4 text-[13px] text-white/40">
          {voiceState === 'listening' && 'Listening...'}
          {voiceState === 'processing' && 'Processing...'}
          {voiceState === 'speaking' && 'Speaking...'}
        </p>

        {transcript && (
          <div className="fade-up mb-5 rounded-xl border border-white/[0.04] bg-white/[0.03] px-4 py-3">
            <p className="text-[13px] leading-[1.6] text-white/50">{transcript}</p>
          </div>
        )}

        <button
          onClick={onStop}
          className="mx-auto flex items-center gap-2 rounded-full border border-white/[0.08] bg-white/[0.04] px-5 py-2.5 text-[12px] text-white/50 transition-all duration-200 hover:border-white/[0.15] hover:text-white/70"
        >
          <MicOff className="size-3.5" />
          End voice
        </button>
      </div>
    </div>
  );
}
