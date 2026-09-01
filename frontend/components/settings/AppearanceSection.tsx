'use client';

import type { AnimationSpeed, SettingsData, Theme } from '@/types/settings';
import { ACCENT_COLORS } from '@/types/settings';

interface AppearanceSectionProps {
  appearance: SettingsData['appearance'];
  onUpdate: (data: Partial<SettingsData['appearance']>) => void;
}

export function AppearanceSection({ appearance, onUpdate }: AppearanceSectionProps) {
  return (
    <div className="settings-fade-up space-y-6">
      <SettingRow label="Accent Color">
        <div className="flex items-center gap-2.5">
          {ACCENT_COLORS.map((c) => (
            <button
              key={c.id}
              onClick={() => onUpdate({ accent_color: c.id })}
              className={`color-swatch ${appearance.accent_color === c.id ? 'active' : ''}`}
              style={{ backgroundColor: c.color }}
              title={c.label}
            />
          ))}
        </div>
      </SettingRow>

      <SettingRow label="Theme">
        <SegmentedControl
          options={[
            { value: 'dark', label: 'Dark' },
            { value: 'light', label: 'Light' },
            { value: 'system', label: 'System' },
          ]}
          value={appearance.theme}
          onChange={(v) => onUpdate({ theme: v as Theme })}
        />
      </SettingRow>

      <SettingRow label="Background Motion" description="Subtle particle and fog animations">
        <Toggle
          checked={appearance.background_motion}
          onChange={(v) => onUpdate({ background_motion: v })}
        />
      </SettingRow>

      <SettingRow label="Particle Density">
        <SegmentedControl
          options={[
            { value: 'low', label: 'Low' },
            { value: 'medium', label: 'Medium' },
            { value: 'high', label: 'High' },
          ]}
          value={appearance.particle_density}
          onChange={(v) => onUpdate({ particle_density: v as 'low' | 'medium' | 'high' })}
        />
      </SettingRow>

      <SettingRow label="Animation Speed">
        <SegmentedControl
          options={[
            { value: 'slow', label: 'Slow' },
            { value: 'normal', label: 'Normal' },
            { value: 'fast', label: 'Fast' },
          ]}
          value={appearance.animation_speed}
          onChange={(v) => onUpdate({ animation_speed: v as AnimationSpeed })}
        />
      </SettingRow>
    </div>
  );
}

function SettingRow({
  label,
  description,
  children,
}: {
  label: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div className="min-w-0 flex-1">
        <span className="text-[13px] text-white/60">{label}</span>
        {description && <p className="mt-0.5 text-[11px] text-white/20">{description}</p>}
      </div>
      {children}
    </div>
  );
}

function SegmentedControl({
  options,
  value,
  onChange,
}: {
  options: { value: string; label: string }[];
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="segmented-control">
      {options.map((opt) => (
        <button
          key={opt.value}
          onClick={() => onChange(opt.value)}
          className={`segmented-btn ${value === opt.value ? 'active' : ''}`}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}

function Toggle({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label="Background Motion"
      onClick={() => onChange(!checked)}
      className={`toggle-switch ${checked ? 'active' : ''}`}
    >
      <div className="toggle-knob" />
    </button>
  );
}

export { SegmentedControl, Toggle, SettingRow };
