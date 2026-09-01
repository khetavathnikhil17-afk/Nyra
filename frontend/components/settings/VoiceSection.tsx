'use client';

import { useState } from 'react';
import { Pause, Play } from 'lucide-react';
import type { SettingsData } from '@/types/settings';
import { AVAILABLE_VOICES } from '@/types/settings';
import { SettingRow } from './AppearanceSection';

interface VoiceSectionProps {
  voice: SettingsData['voice'];
  onUpdate: (data: Partial<SettingsData['voice']>) => void;
}

export function VoiceSection({ voice, onUpdate }: VoiceSectionProps) {
  const [previewing, setPreviewing] = useState<string | null>(null);

  return (
    <div className="settings-fade-up space-y-6">
      {/* Voice Cards */}
      <div className="grid grid-cols-2 gap-2">
        {AVAILABLE_VOICES.map((v) => (
          <div
            key={v.id}
            role="button"
            tabIndex={0}
            onClick={() => onUpdate({ selected_voice: v.id })}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onUpdate({ selected_voice: v.id });
              }
            }}
            className={`flex items-center gap-3 rounded-xl border px-4 py-3.5 text-left transition-all duration-200 ${
              voice.selected_voice === v.id
                ? 'border-white/[0.1] bg-white/[0.06]'
                : 'border-white/[0.04] bg-white/[0.02] hover:border-white/[0.08] hover:bg-white/[0.04]'
            }`}
          >
            <button
              type="button"
              aria-label={previewing === v.id ? 'Pause preview' : 'Play preview'}
              onClick={(e) => {
                e.stopPropagation();
                setPreviewing(previewing === v.id ? null : v.id);
              }}
              className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-white/[0.04] text-white/30 transition-colors duration-200 hover:bg-white/[0.08] hover:text-white/60"
            >
              {previewing === v.id ? <Pause className="size-3.5" /> : <Play className="size-3.5" />}
            </button>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="text-[13px] font-medium text-white/70">{v.name}</span>
                {voice.selected_voice === v.id && (
                  <span className="size-1.5 rounded-full bg-emerald-400/60" />
                )}
              </div>
              <p className="mt-0.5 text-[11px] text-white/30">{v.description}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Sliders */}
      <div className="space-y-4">
        <SliderRow
          label="Speed"
          value={voice.speed}
          min={0.5}
          max={2}
          step={0.1}
          unit="x"
          onChange={(v) => onUpdate({ speed: v })}
        />
        <SliderRow
          label="Pitch"
          value={voice.pitch}
          min={0.5}
          max={2}
          step={0.1}
          unit="x"
          onChange={(v) => onUpdate({ pitch: v })}
        />
        <SliderRow
          label="Expressiveness"
          value={voice.expressiveness}
          min={0}
          max={1}
          step={0.05}
          unit="%"
          onChange={(v) => onUpdate({ expressiveness: v })}
        />
        <SliderRow
          label="Pause Length"
          value={voice.pause_length}
          min={0}
          max={2}
          step={0.1}
          unit="s"
          onChange={(v) => onUpdate({ pause_length: v })}
        />
      </div>

      <SettingRow label="Speaking Style">
        <div className="segmented-control">
          {(['natural', 'formal', 'casual'] as const).map((s) => (
            <button
              key={s}
              onClick={() => onUpdate({ speaking_style: s })}
              className={`segmented-btn ${voice.speaking_style === s ? 'active' : ''}`}
            >
              {s.charAt(0).toUpperCase() + s.slice(1)}
            </button>
          ))}
        </div>
      </SettingRow>
    </div>
  );
}

function SliderRow({
  label,
  value,
  min,
  max,
  step,
  unit,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  onChange: (v: number) => void;
}) {
  const display = unit === '%' ? `${Math.round(value * 100)}%` : `${value}${unit}`;
  return (
    <div className="flex items-center gap-4">
      <span className="w-28 shrink-0 text-[13px] text-white/50">{label}</span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className="settings-slider flex-1"
      />
      <span className="w-10 text-right text-[12px] text-white/30">{display}</span>
    </div>
  );
}
