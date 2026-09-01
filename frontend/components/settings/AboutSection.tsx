'use client';

export function AboutSection() {
  return (
    <div className="settings-fade-up space-y-3">
      <InfoRow label="Version" value="0.1.0" />
      <InfoRow label="Build" value="2026.08.01" />
      <InfoRow label="Release Channel" value="Preview" />
      <div className="border-t border-white/[0.04] pt-3">
        <div className="flex gap-4">
          <span className="cursor-pointer text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/50">
            Licenses
          </span>
          <span className="cursor-pointer text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/50">
            Privacy Policy
          </span>
          <span className="cursor-pointer text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/50">
            Terms
          </span>
        </div>
      </div>
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between rounded-lg px-3 py-2">
      <span className="text-[12px] text-white/30">{label}</span>
      <span className="text-[12px] text-white/50">{value}</span>
    </div>
  );
}
