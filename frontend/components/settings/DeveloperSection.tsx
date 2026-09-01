'use client';

import { Copy, Terminal } from 'lucide-react';
import type { SettingsData } from '@/types/settings';
import { SettingRow } from './AppearanceSection';

interface DeveloperSectionProps {
  developer: SettingsData['developer'];
  onUpdate: (data: Partial<SettingsData['developer']>) => void;
}

export function DeveloperSection({ developer, onUpdate }: DeveloperSectionProps) {
  if (!developer.enabled) return null;

  return (
    <div className="settings-fade-up space-y-5">
      <SettingRow label="Developer Mode">
        <button
          type="button"
          role="switch"
          aria-checked={developer.enabled}
          aria-label="Developer Mode"
          onClick={() => onUpdate({ enabled: !developer.enabled })}
          className={`toggle-switch ${developer.enabled ? 'active' : ''}`}
        >
          <div className="toggle-knob" />
        </button>
      </SettingRow>

      <div className="space-y-2">
        <InfoRow label="API Endpoint" value={developer.api_endpoint} />
        <InfoRow label="Model" value={developer.model} />
        <InfoRow label="Latency" value={developer.latency} />
        <InfoRow label="Tool Status" value={developer.tool_status} />
      </div>

      <SettingRow label="Reasoning Mode">
        <button
          type="button"
          role="switch"
          aria-checked={developer.reasoning_mode}
          aria-label="Reasoning Mode"
          onClick={() => onUpdate({ reasoning_mode: !developer.reasoning_mode })}
          className={`toggle-switch ${developer.reasoning_mode ? 'active' : ''}`}
        >
          <div className="toggle-knob" />
        </button>
      </SettingRow>

      <SettingRow label="Memory Cache">
        <button
          type="button"
          role="switch"
          aria-checked={developer.memory_cache}
          aria-label="Memory Cache"
          onClick={() => onUpdate({ memory_cache: !developer.memory_cache })}
          className={`toggle-switch ${developer.memory_cache ? 'active' : ''}`}
        >
          <div className="toggle-knob" />
        </button>
      </SettingRow>

      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => {
            navigator.clipboard?.writeText(JSON.stringify(developer, null, 2));
          }}
          className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.03] px-3.5 py-2 text-[12px] text-white/45 transition-all duration-200 hover:border-white/[0.12] hover:text-white/65"
        >
          <Terminal className="size-3.5" />
          View Logs
        </button>
        <button
          type="button"
          onClick={() => {
            const debugInfo = JSON.stringify(developer, null, 2);
            navigator.clipboard?.writeText(debugInfo);
          }}
          className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.03] px-3.5 py-2 text-[12px] text-white/45 transition-all duration-200 hover:border-white/[0.12] hover:text-white/65"
        >
          <Copy className="size-3.5" />
          Copy Debug Info
        </button>
      </div>
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between rounded-lg px-3 py-2">
      <span className="text-[12px] text-white/30">{label}</span>
      <span className="font-mono text-[12px] text-white/45">{value}</span>
    </div>
  );
}
