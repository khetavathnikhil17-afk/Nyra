'use client';

import Image from 'next/image';
import { PanelRightClose, PanelRightOpen } from 'lucide-react';
import type { Conversation } from '@/types/chat';

interface ChatHeaderProps {
  conversation: Conversation | null;
  panelOpen: boolean;
  onTogglePanel: () => void;
}

export function ChatHeader({ conversation, panelOpen, onTogglePanel }: ChatHeaderProps) {
  return (
    <header className="flex items-center justify-between px-6 py-3.5">
      <div className="flex items-center gap-3">
        <Image
          src="/nyra-avatar.jpg"
          alt=""
          width={28}
          height={28}
          className="rounded-lg object-cover"
        />
        <div>
          <h2 className="text-[14px] leading-[1.3] font-medium text-white/85">
            {conversation?.title || 'New conversation'}
          </h2>
          <div className="flex items-center gap-1.5">
            <span className="size-1.5 rounded-full bg-emerald-500/70" />
            <span className="text-[11px] text-white/35">Online</span>
          </div>
        </div>
      </div>
      <button
        onClick={onTogglePanel}
        className="flex size-8 items-center justify-center rounded-lg text-white/30 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:bg-white/[0.04] hover:text-white/60"
        title={panelOpen ? 'Close context panel' : 'Open context panel'}
      >
        {panelOpen ? <PanelRightClose className="size-4" /> : <PanelRightOpen className="size-4" />}
      </button>
    </header>
  );
}
