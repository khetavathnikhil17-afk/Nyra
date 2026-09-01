'use client';

import type { MemoryUsage, ResponseLength, SettingsData } from '@/types/settings';
import { SegmentedControl, SettingRow } from './AppearanceSection';

interface ConversationSectionProps {
  conversation: SettingsData['conversation'];
  onUpdate: (data: Partial<SettingsData['conversation']>) => void;
}

export function ConversationSection({ conversation, onUpdate }: ConversationSectionProps) {
  return (
    <div className="settings-fade-up space-y-6">
      <SettingRow label="Response Length">
        <SegmentedControl
          options={[
            { value: 'concise', label: 'Concise' },
            { value: 'balanced', label: 'Balanced' },
            { value: 'detailed', label: 'Detailed' },
          ]}
          value={conversation.response_length}
          onChange={(v) => onUpdate({ response_length: v as ResponseLength })}
        />
      </SettingRow>

      <div className="space-y-4">
        <SliderRow
          label="Creativity"
          value={conversation.creativity}
          onChange={(v) => onUpdate({ creativity: v })}
        />
        <SliderRow
          label="Technical Depth"
          value={conversation.technical_depth}
          onChange={(v) => onUpdate({ technical_depth: v })}
        />
        <SliderRow
          label="Humor"
          value={conversation.humor}
          onChange={(v) => onUpdate({ humor: v })}
        />
        <SliderRow
          label="Curiosity"
          value={conversation.curiosity}
          onChange={(v) => onUpdate({ curiosity: v })}
        />
        <SliderRow
          label="Proactiveness"
          value={conversation.proactiveness}
          onChange={(v) => onUpdate({ proactiveness: v })}
        />
      </div>

      <SettingRow label="Memory Usage" description="How Nyra uses your conversation history">
        <SegmentedControl
          options={[
            { value: 'automatic', label: 'Auto' },
            { value: 'manual', label: 'Manual' },
            { value: 'disabled', label: 'Off' },
          ]}
          value={conversation.memory_usage}
          onChange={(v) => onUpdate({ memory_usage: v as MemoryUsage })}
        />
      </SettingRow>
    </div>
  );
}

function SliderRow({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
}) {
  return (
    <div className="flex items-center gap-4">
      <span className="w-28 shrink-0 text-[13px] text-white/50">{label}</span>
      <input
        type="range"
        min={0}
        max={1}
        step={0.05}
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className="settings-slider flex-1"
      />
      <span className="w-10 text-right text-[12px] text-white/30">{Math.round(value * 100)}%</span>
    </div>
  );
}
