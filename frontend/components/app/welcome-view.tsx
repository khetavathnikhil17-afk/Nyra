'use client';

import { useEffect, useState } from 'react';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { Mic, Settings as SettingsLucide, Sliders, Volume2, X } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import './portrait.css';

interface WelcomeViewProps {
  startButtonText: string;
  onStartCall: () => void;
}

function AudioWaveIcon() {
  return (
    <div className="flex items-center gap-[3px]">
      {[0, 1, 2, 3, 4].map((i) => (
        <div
          key={i}
          className="w-[2.5px] rounded-full bg-[#38bdf8] shadow-[0_0_6px_#38bdf8]"
          style={{
            height: `${12 + (i === 2 ? 8 : i === 1 || i === 3 ? 5 : 0)}px`,
            animation: `waveBar 1.8s ease-in-out ${i * 0.18}s infinite alternate`,
          }}
        />
      ))}
    </div>
  );
}

function VoiceIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M12 3v18" />
      <path d="M8 7v10" />
      <path d="M16 7v10" />
      <path d="M4 10v4" />
      <path d="M20 10v4" />
    </svg>
  );
}

function TextIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
    </svg>
  );
}

function VisionIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

function GridIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <rect x="14" y="14" width="7" height="7" rx="1.5" />
    </svg>
  );
}

function ArrowRight() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M5 12h14" />
      <path d="M12 5l7 7-7 7" />
    </svg>
  );
}

function SlidersIcon() {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <line x1="4" y1="21" x2="4" y2="14" />
      <line x1="4" y1="10" x2="4" y2="3" />
      <line x1="12" y1="21" x2="12" y2="12" />
      <line x1="12" y1="8" x2="12" y2="3" />
      <line x1="20" y1="21" x2="20" y2="16" />
      <line x1="20" y1="12" x2="20" y2="3" />
      <line x1="1" y1="14" x2="7" y2="14" />
      <line x1="9" y1="8" x2="15" y2="8" />
      <line x1="17" y1="16" x2="23" y2="16" />
    </svg>
  );
}

function LayoutIcon() {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
      <line x1="3" y1="9" x2="21" y2="9" />
      <line x1="9" y1="21" x2="9" y2="9" />
    </svg>
  );
}

function FileTextIcon() {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
      <polyline points="10 9 9 9 8 9" />
    </svg>
  );
}

type AppMode = 'voice' | 'text' | 'vision';

export const WelcomeView = ({
  startButtonText,
  onStartCall,
  ref,
}: React.ComponentProps<'div'> & WelcomeViewProps) => {
  const [activeMode, setActiveMode] = useState<AppMode>('voice');
  const [isAudioModalOpen, setIsAudioModalOpen] = useState(false);
  const [micVolume, setMicVolume] = useState(85);
  const [outputVolume, setOutputVolume] = useState(90);
  const [noiseReduction, setNoiseReduction] = useState(true);
  const router = useRouter();
  const { user } = useAuth();

  // Load audio settings from localStorage
  useEffect(() => {
    try {
      const saved = localStorage.getItem('nyra-audio-settings');
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed.micVolume !== undefined) setMicVolume(parsed.micVolume);
        if (parsed.outputVolume !== undefined) setOutputVolume(parsed.outputVolume);
        if (parsed.noiseReduction !== undefined) setNoiseReduction(parsed.noiseReduction);
      }
    } catch {
      // ignore
    }
  }, []);

  const saveAudioSettings = () => {
    try {
      localStorage.setItem(
        'nyra-audio-settings',
        JSON.stringify({ micVolume, outputVolume, noiseReduction })
      );
    } catch {
      // ignore
    }
    setIsAudioModalOpen(false);
  };

  const handleSettingsClick = () => {
    if (user) {
      router.push('/dashboard/settings');
    } else {
      router.push('/login');
    }
  };

  const handleDashboardClick = () => {
    if (user) {
      router.push('/dashboard');
    } else {
      router.push('/login');
    }
  };

  const handleProfileClick = () => {
    if (user) {
      router.push('/dashboard/settings');
    } else {
      router.push('/login');
    }
  };

  const modes: { id: AppMode; label: string; icon: React.ReactNode }[] = [
    { id: 'voice', label: 'Voice', icon: <VoiceIcon /> },
    { id: 'text', label: 'Text', icon: <TextIcon /> },
    { id: 'vision', label: 'Vision', icon: <VisionIcon /> },
  ];

  const handleCtaClick = () => {
    if (activeMode === 'text') {
      router.push('/dashboard/chat');
    } else if (activeMode === 'vision') {
      router.push('/dashboard/chat');
    } else {
      onStartCall();
    }
  };

  const getCtaLabel = () => {
    if (activeMode === 'voice') return startButtonText || 'TALK TO NYRA';
    if (activeMode === 'text') return 'START TEXT CHAT';
    if (activeMode === 'vision') return 'START VISION MODE';
    return startButtonText;
  };

  const handleKeyDownModes = (e: React.KeyboardEvent) => {
    const currentIndex = modes.findIndex((m) => m.id === activeMode);
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
      e.preventDefault();
      const nextIndex = (currentIndex + 1) % modes.length;
      setActiveMode(modes[nextIndex].id);
    } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
      e.preventDefault();
      const prevIndex = (currentIndex - 1 + modes.length) % modes.length;
      setActiveMode(modes[prevIndex].id);
    } else if (e.key === 'Home') {
      e.preventDefault();
      setActiveMode(modes[0].id);
    } else if (e.key === 'End') {
      e.preventDefault();
      setActiveMode(modes[modes.length - 1].id);
    }
  };

  return (
    <div
      ref={ref}
      className="landing-root relative flex w-full flex-col justify-between overflow-hidden select-none"
    >
      {/* ── Left HUD Sidebar Nav ────────────────────────────────────────── */}
      <aside
        aria-label="Quick Actions Sidebar"
        className="pointer-events-auto fixed top-1/2 left-6 z-20 hidden -translate-y-1/2 flex-col items-center gap-5 md:flex lg:left-8"
      >
        <span className="size-1.5 rounded-full bg-[#38bdf8] shadow-[0_0_8px_#38bdf8]" />
        <span className="h-10 w-[1px] bg-gradient-to-b from-[#38bdf8]/50 to-[#38bdf8]/10" />

        <button
          type="button"
          aria-label="Audio Controls"
          title="Audio Controls"
          onClick={() => setIsAudioModalOpen(true)}
          className="relative rounded-xl p-2 text-white/40 transition-colors hover:bg-white/[0.06] hover:text-[#38bdf8] focus-visible:ring-1 focus-visible:ring-[#38bdf8] focus-visible:outline-none"
        >
          <span className="absolute top-1 right-1 size-1 rounded-full bg-[#38bdf8] shadow-[0_0_6px_#38bdf8]" />
          <SlidersIcon />
        </button>

        <button
          type="button"
          aria-label="Layout Grid"
          title="Layout Grid"
          onClick={handleDashboardClick}
          className="rounded-xl p-2 text-white/40 transition-colors hover:bg-white/[0.06] hover:text-[#38bdf8] focus-visible:ring-1 focus-visible:ring-[#38bdf8] focus-visible:outline-none"
        >
          <LayoutIcon />
        </button>

        <button
          type="button"
          aria-label="System Logs"
          title="System Logs"
          onClick={() => {
            if (user) {
              router.push('/dashboard/activity');
            } else {
              router.push('/login');
            }
          }}
          className="rounded-xl p-2 text-white/40 transition-colors hover:bg-white/[0.06] hover:text-[#38bdf8] focus-visible:ring-1 focus-visible:ring-[#38bdf8] focus-visible:outline-none"
        >
          <FileTextIcon />
        </button>

        <span className="h-10 w-[1px] bg-gradient-to-b from-[#38bdf8]/10 to-[#38bdf8]/50" />
        <span className="size-1.5 rounded-full bg-[#38bdf8]/60 shadow-[0_0_6px_#38bdf8]" />
      </aside>

      {/* ── Top Header Bar ────────────────────────────────────────────── */}
      <header className="landing-header relative z-10 flex shrink-0 items-center justify-between px-8 pt-4 lg:px-12">
        <div className="flex cursor-pointer items-center gap-3.5" onClick={() => router.push('/')}>
          <div className="flex size-9 items-center justify-center overflow-hidden rounded-xl border border-[#38bdf8]/40 bg-black/40 p-0.5 shadow-[0_0_15px_rgba(56,189,248,0.25)] transition-transform duration-200 hover:scale-105">
            <Image
              src="/nyra-avatar.jpg"
              alt="Nyra Logo"
              width={32}
              height={32}
              className="rounded-lg object-cover"
            />
          </div>
          <span className="font-sans text-[13px] font-semibold tracking-[0.25em] text-white/90 uppercase">
            N Y R A
          </span>
        </div>

        <button
          type="button"
          onClick={handleSettingsClick}
          className="group flex cursor-pointer items-center gap-2 rounded-full border border-white/[0.06] bg-white/[0.03] px-4 py-2 text-[13px] text-white/60 backdrop-blur-md transition-all duration-200 hover:border-[#38bdf8]/30 hover:bg-white/[0.06] hover:text-white focus-visible:ring-2 focus-visible:ring-[#38bdf8] focus-visible:outline-none"
        >
          <SettingsLucide size={16} />
          <span>Settings</span>
          <span className="size-1.5 rounded-full bg-[#38bdf8] shadow-[0_0_8px_#38bdf8] transition-transform group-hover:scale-125" />
        </button>
      </header>

      {/* ── Main Center Hero ────────────────────────────────────────── */}
      <main className="landing-hero relative z-10 flex flex-1 flex-col items-center justify-center py-2">
        <div className="relative flex w-full max-w-4xl items-center justify-center">
          <div className="portrait-container">
            <div className="portrait">
              <div className="glow" />
              <div className="ring1">
                <div className="node" />
                <div className="node" />
              </div>
              <div className="ring2">
                <div className="node" />
                <div className="node" />
                <div className="node" />
              </div>
              <div className="ring3">
                <div className="node" />
                <div className="node" />
              </div>
              <Image
                src="/nyra-avatar.jpg"
                alt="Nyra Avatar"
                width={176}
                height={176}
                className="image"
                priority
              />
            </div>
          </div>

          <div className="pointer-events-auto absolute top-1/2 right-4 z-20 hidden -translate-y-1/2 lg:block xl:right-12">
            <div className="w-56 rounded-2xl border border-[#38bdf8]/25 bg-[#07132b]/65 p-4 shadow-[0_0_25px_rgba(56,189,248,0.15)] backdrop-blur-xl transition-all duration-300 hover:border-[#38bdf8]/45">
              <div className="flex items-center gap-2">
                <span className="size-2 animate-pulse rounded-full bg-[#38bdf8] shadow-[0_0_10px_#38bdf8]" />
                <span className="text-[11px] font-bold tracking-widest text-[#38bdf8] uppercase">
                  NYRA ONLINE
                </span>
              </div>
              <p className="mt-1.5 font-sans text-[12px] leading-relaxed text-white/60">
                Always here. Always listening.
              </p>
              <div className="mt-3 flex h-5 w-full items-center justify-center">
                <svg className="h-full w-full text-[#38bdf8]" viewBox="0 0 160 20" fill="none">
                  <path
                    d="M0 10 Q20 3, 40 10 T80 10 T120 10 T160 10"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeOpacity="0.8"
                    fill="none"
                  >
                    <animate
                      attributeName="d"
                      dur="2.5s"
                      repeatCount="indefinite"
                      values="
                        M0 10 Q20 3, 40 10 T80 10 T120 10 T160 10;
                        M0 10 Q20 17, 40 10 T80 10 T120 10 T160 10;
                        M0 10 Q20 3, 40 10 T80 10 T120 10 T160 10
                      "
                    />
                  </path>
                </svg>
              </div>
            </div>
          </div>
        </div>

        <h1 className="landing-headline mt-6 text-center font-sans font-medium tracking-tight text-white lg:mt-8">
          Talk naturally with <span className="nyra-gradient">Nyra</span>
        </h1>

        <p className="landing-subtitle mt-2.5 max-w-[560px] text-center font-sans leading-relaxed tracking-normal text-white/50">
          An AI that remembers, understands and grows with you.
        </p>

        <button
          type="button"
          onClick={handleCtaClick}
          className="btn-cta pointer-events-auto mt-6 cursor-pointer focus-visible:ring-2 focus-visible:ring-[#38bdf8] focus-visible:outline-none"
        >
          {activeMode === 'voice' && <AudioWaveIcon />}
          {activeMode === 'text' && <TextIcon />}
          {activeMode === 'vision' && <VisionIcon />}
          <span>{getCtaLabel()}</span>
        </button>

        <div className="pointer-events-auto mt-6">
          <div
            role="tablist"
            aria-label="Interaction Modes"
            onKeyDown={handleKeyDownModes}
            className="flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-[#07132b]/60 px-3 py-2 shadow-lg backdrop-blur-xl"
          >
            {modes.map((mode, index) => {
              const isActive = activeMode === mode.id;
              return (
                <div key={mode.id} className="flex items-center">
                  {index > 0 && <span className="mx-2 h-4 w-[1px] bg-white/10" />}
                  <button
                    role="tab"
                    id={`tab-${mode.id}`}
                    aria-selected={isActive}
                    aria-controls={`panel-${mode.id}`}
                    tabIndex={isActive ? 0 : -1}
                    onClick={() => setActiveMode(mode.id)}
                    className="group relative flex flex-col items-center px-4 py-1.5 transition-colors focus-visible:outline-none"
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className={`transition-all duration-200 ${isActive ? 'text-[#38bdf8]' : 'text-white/40 group-hover:text-white/70'}`}
                      >
                        {mode.icon}
                      </span>
                      <span
                        className={`font-sans text-[13px] font-medium transition-all duration-200 ${isActive ? 'font-semibold text-white' : 'text-white/50 group-hover:text-white/80'}`}
                      >
                        {mode.label}
                      </span>
                    </div>
                    <span
                      className={`mt-1 block h-[2px] rounded-full transition-all duration-300 ${isActive ? 'w-8 bg-[#38bdf8] shadow-[0_0_8px_#38bdf8]' : 'w-0 bg-transparent group-hover:w-4 group-hover:bg-white/20'}`}
                    />
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      </main>

      {/* ── Bottom Dock Bar ──────────────────────────────────────────── */}
      <footer className="landing-dock relative z-10 flex shrink-0 items-center justify-between px-8 pb-4 lg:px-12">
        <div
          role="button"
          tabIndex={0}
          onClick={handleProfileClick}
          onKeyDown={(e) => e.key === 'Enter' && handleProfileClick()}
          className="flex cursor-pointer items-center gap-3 rounded-full border border-white/[0.08] bg-[#07132b]/60 px-3.5 py-1.5 shadow-md backdrop-blur-xl transition-all duration-200 hover:border-[#38bdf8]/40 hover:bg-[#07132b]/80 focus-visible:ring-2 focus-visible:ring-[#38bdf8] focus-visible:outline-none"
        >
          <div className="flex size-7 items-center justify-center rounded-full border border-[#38bdf8]/40 bg-[#38bdf8]/20 text-[12px] font-bold text-[#38bdf8] shadow-[0_0_8px_rgba(56,189,248,0.3)]">
            N
          </div>
          <div>
            <div className="text-[13px] leading-tight font-medium text-white/90">Nyra</div>
            <div className="mt-0.5 flex items-center gap-1.5 text-[11px] leading-none text-[#38bdf8]/80">
              <span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_6px_#34d399]" />
              Online
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={handleDashboardClick}
          className="flex cursor-pointer items-center gap-2.5 rounded-full border border-white/[0.08] bg-[#07132b]/60 px-5 py-2 text-[13px] text-white/70 shadow-md backdrop-blur-xl transition-all duration-200 hover:border-[#38bdf8]/40 hover:bg-[#07132b]/80 hover:text-white focus-visible:ring-2 focus-visible:ring-[#38bdf8] focus-visible:outline-none"
        >
          <GridIcon />
          <span>Dashboard</span>
          <ArrowRight />
        </button>
      </footer>

      {/* ── Audio Controls Modal ──────────────────────────────────────── */}
      {isAudioModalOpen && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-md duration-200">
          <div className="w-full max-w-md rounded-2xl border border-[#38bdf8]/30 bg-[#07132b]/90 p-6 shadow-[0_0_40px_rgba(56,189,248,0.2)] backdrop-blur-2xl">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <div className="flex items-center gap-2.5">
                <Sliders className="size-5 text-[#38bdf8]" />
                <h2 className="text-base font-semibold text-white">Audio & Voice Controls</h2>
              </div>
              <button
                onClick={() => setIsAudioModalOpen(false)}
                className="rounded-lg p-1.5 text-white/50 transition-colors hover:bg-white/10 hover:text-white"
              >
                <X className="size-4" />
              </button>
            </div>

            <div className="mt-4 space-y-5">
              {/* Mic volume */}
              <div>
                <div className="mb-1.5 flex justify-between text-xs font-medium text-white/80">
                  <span className="flex items-center gap-1.5">
                    <Mic className="size-3.5 text-[#38bdf8]" /> Microphone Input Level
                  </span>
                  <span className="text-[#38bdf8]">{micVolume}%</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={micVolume}
                  onChange={(e) => setMicVolume(Number(e.target.value))}
                  className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-white/10 accent-[#38bdf8]"
                />
              </div>

              {/* Output volume */}
              <div>
                <div className="mb-1.5 flex justify-between text-xs font-medium text-white/80">
                  <span className="flex items-center gap-1.5">
                    <Volume2 className="size-3.5 text-[#38bdf8]" /> Speaker Output Level
                  </span>
                  <span className="text-[#38bdf8]">{outputVolume}%</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={outputVolume}
                  onChange={(e) => setOutputVolume(Number(e.target.value))}
                  className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-white/10 accent-[#38bdf8]"
                />
              </div>

              {/* Noise cancellation */}
              <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] p-3.5">
                <div>
                  <div className="text-xs font-medium text-white">AI Noise Suppression</div>
                  <div className="text-[11px] text-white/50">Filter out background noise</div>
                </div>
                <input
                  type="checkbox"
                  checked={noiseReduction}
                  onChange={(e) => setNoiseReduction(e.target.checked)}
                  className="size-4 cursor-pointer accent-[#38bdf8]"
                />
              </div>
            </div>

            <div className="mt-6 flex justify-end border-t border-white/10 pt-4">
              <button
                onClick={saveAudioSettings}
                className="rounded-full bg-[#38bdf8] px-5 py-2 text-xs font-semibold text-[#07132b] transition-transform hover:scale-105"
              >
                Save Settings
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
