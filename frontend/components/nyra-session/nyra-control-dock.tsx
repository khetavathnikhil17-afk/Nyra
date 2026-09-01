'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Track } from 'livekit-client';
import {
  MessageSquare,
  Mic,
  MicOff,
  PhoneOff,
  ScreenShare,
  ScreenShareOff,
  Settings,
  Video,
  VideoOff,
} from 'lucide-react';
import { type AgentState, useChat, useSessionContext } from '@livekit/components-react';
import { useTrackToggle } from '@livekit/components-react';
import { cn } from '@/lib/shadcn/utils';

interface NyraControlDockProps {
  state?: AgentState;
  onEndCall: () => void;
  onNavigateHome: () => void;
  isChatOpen?: boolean;
  onToggleChat?: () => void;
  className?: string;
}

export function NyraControlDock({
  onEndCall,
  isChatOpen = false,
  onToggleChat,
  className,
}: NyraControlDockProps) {
  const router = useRouter();
  const { send } = useChat();
  const session = useSessionContext();

  const microphoneToggle = useTrackToggle({
    source: Track.Source.Microphone,
  });

  const cameraToggle = useTrackToggle({
    source: Track.Source.Camera,
  });

  const screenShareToggle = useTrackToggle({
    source: Track.Source.ScreenShare,
  });

  const isConnected = session.isConnected;

  return (
    <div className={cn('pointer-events-auto relative z-50', className)}>
      {/* Chat input panel */}
      {isChatOpen && (
        <ChatInputPanel
          onSend={async (msg) => await send(msg)}
          onClose={onToggleChat ? () => onToggleChat() : undefined}
        />
      )}

      {/* Control dock */}
      <div className="nyra-dock mx-auto flex w-fit items-center gap-2 rounded-full border border-white/[0.08] bg-[#0a0f1a]/80 px-4 py-2.5 shadow-[0_8px_32px_rgba(0,0,0,0.4)] backdrop-blur-xl md:gap-3 md:px-6 md:py-3">
        {/* Microphone */}
        <ControlButton
          icon={microphoneToggle.enabled ? Mic : MicOff}
          label={microphoneToggle.enabled ? 'Mute' : 'Unmute'}
          isActive={microphoneToggle.enabled}
          isDanger={false}
          onClick={microphoneToggle.toggle}
          disabled={!isConnected}
        />

        {/* Camera */}
        <ControlButton
          icon={cameraToggle.enabled ? Video : VideoOff}
          label={cameraToggle.enabled ? 'Camera Off' : 'Camera On'}
          isActive={cameraToggle.enabled}
          isDanger={false}
          onClick={cameraToggle.toggle}
          disabled={!isConnected}
        />

        {/* Screen Share */}
        <ControlButton
          icon={screenShareToggle.enabled ? ScreenShareOff : ScreenShare}
          label={screenShareToggle.enabled ? 'Stop Sharing' : 'Share Screen'}
          isActive={screenShareToggle.enabled}
          isDanger={false}
          onClick={screenShareToggle.toggle}
          disabled={!isConnected}
        />

        {/* Divider */}
        <div className="mx-1 h-6 w-px bg-white/10 md:mx-2" />

        {/* Chat */}
        <ControlButton
          icon={MessageSquare}
          label="Chat"
          isActive={isChatOpen}
          isDanger={false}
          onClick={onToggleChat ? () => onToggleChat() : undefined}
          disabled={!isConnected}
        />

        {/* Settings */}
        <ControlButton
          icon={Settings}
          label="Settings"
          isActive={false}
          isDanger={false}
          onClick={() => router.push('/dashboard/settings')}
          disabled={!isConnected}
        />

        {/* Divider */}
        <div className="mx-1 h-6 w-px bg-white/10 md:mx-2" />

        {/* End Call */}
        <ControlButton
          icon={PhoneOff}
          label="End Call"
          isActive={false}
          isDanger={true}
          onClick={onEndCall}
          disabled={!isConnected}
        />
      </div>
    </div>
  );
}

interface ControlButtonProps {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  isActive: boolean;
  isDanger: boolean;
  onClick?: () => void;
  disabled?: boolean;
}

function ControlButton({
  icon: Icon,
  label,
  isActive,
  isDanger,
  onClick,
  disabled,
}: ControlButtonProps) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      disabled={disabled}
      className={cn(
        'group relative flex size-10 items-center justify-center rounded-full transition-all duration-200 md:size-11',
        isDanger
          ? 'bg-red-500/15 text-red-400 hover:bg-red-500/25 hover:text-red-300 hover:shadow-[0_0_20px_rgba(239,68,68,0.3)]'
          : isActive
            ? 'bg-[#38bdf8]/15 text-[#38bdf8] hover:bg-[#38bdf8]/25 hover:shadow-[0_0_20px_rgba(56,189,248,0.2)]'
            : 'bg-white/[0.04] text-white/50 hover:bg-white/[0.08] hover:text-white/80 hover:shadow-[0_0_15px_rgba(255,255,255,0.05)]',
        disabled && 'pointer-events-none opacity-40'
      )}
    >
      <Icon className="size-[18px]" />

      {/* Tooltip */}
      <span className="pointer-events-none absolute -top-10 left-1/2 -translate-x-1/2 rounded-lg bg-black/90 px-2.5 py-1 text-[10px] font-medium whitespace-nowrap text-white/80 opacity-0 shadow-lg transition-opacity duration-150 group-hover:opacity-100">
        {label}
      </span>
    </button>
  );
}

interface ChatInputPanelProps {
  onSend: (message: string) => Promise<unknown>;
  onClose?: () => void;
}

function ChatInputPanel({ onSend, onClose }: ChatInputPanelProps) {
  const [message, setMessage] = useState('');
  const [isSending, setIsSending] = useState(false);

  const handleSend = async () => {
    if (!message.trim() || isSending) return;
    setIsSending(true);
    try {
      await onSend(message.trim());
      setMessage('');
    } catch {
      // ignore
    } finally {
      setIsSending(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="nyra-chat-panel mx-auto mb-3 flex w-full max-w-2xl items-center gap-2 rounded-2xl border border-white/[0.08] bg-[#0a0f1a]/90 px-4 py-2.5 shadow-[0_4px_24px_rgba(0,0,0,0.3)] backdrop-blur-xl">
      <input
        type="text"
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Type a message..."
        autoFocus
        aria-label="Chat message"
        className="flex-1 bg-transparent text-[13px] text-white/80 placeholder:text-white/30 focus:outline-none"
      />
      <button
        type="button"
        aria-label="Send message"
        onClick={handleSend}
        disabled={!message.trim() || isSending}
        className="flex size-8 items-center justify-center rounded-full bg-[#38bdf8]/20 text-[#38bdf8] transition-all hover:bg-[#38bdf8]/30 disabled:opacity-30"
      >
        <svg
          width="14"
          height="14"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <line x1="22" y1="2" x2="11" y2="13" />
          <polygon points="22 2 15 22 11 13 2 9 22 2" />
        </svg>
      </button>
      {onClose && (
        <button
          type="button"
          aria-label="Close chat"
          onClick={onClose}
          className="flex size-8 items-center justify-center rounded-full bg-white/[0.04] text-white/50 transition-all hover:bg-white/[0.08] hover:text-white/80"
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      )}
    </div>
  );
}
