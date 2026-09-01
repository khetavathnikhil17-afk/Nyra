'use client';

import React, { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { AnimatePresence, motion } from 'motion/react';
import {
  useAgent,
  useSessionContext,
  useSessionMessages,
  useVoiceAssistant,
} from '@livekit/components-react';
import { AgentChatTranscript } from '@/components/agents-ui/agent-chat-transcript';
import { cn } from '@/lib/shadcn/utils';
import { NyraAvatar } from './nyra-avatar';
import { NyraControlDock } from './nyra-control-dock';
import { NyraSessionTopBar } from './nyra-session-top-bar';

export interface NyraSessionViewProps {
  className?: string;
}

export function NyraSessionView({ className }: NyraSessionViewProps) {
  const router = useRouter();
  const session = useSessionContext();
  const { state: agentState } = useAgent();
  const { state: voiceState } = useVoiceAssistant();
  const { messages } = useSessionMessages(session);
  const [isChatOpen, setIsChatOpen] = useState(false);

  const endRef = useRef(session.end);
  endRef.current = session.end;

  useEffect(() => {
    const handleBeforeUnload = () => {
      endRef.current();
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
      endRef.current();
    };
  }, []);

  const handleEndCall = () => {
    session.end();
    router.push('/');
  };

  const handleNavigateHome = () => {
    session.end();
    router.push('/');
  };

  return (
    <section
      className={cn(
        'nyra-session-root relative flex h-full w-full flex-col overflow-hidden bg-[#060b18]',
        className
      )}
    >
      {/* ── TOP ZONE ──────────────────────────────────────────────── */}
      <NyraSessionTopBar state={agentState || voiceState} onNavigateHome={handleNavigateHome} />

      {/* ── CENTER ZONE ───────────────────────────────────────────── */}
      <div className="relative flex flex-1 items-center justify-center">
        {/* Chat transcript overlay */}
        <AnimatePresence>
          {isChatOpen && (
            <motion.div
              initial={{ opacity: 0, y: -20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ duration: 0.3, ease: 'easeOut' }}
              className="absolute inset-x-0 top-0 bottom-32 z-40 overflow-hidden md:bottom-40"
            >
              <AgentChatTranscript
                agentState={agentState}
                messages={messages}
                className="mx-auto max-w-2xl **:data-[slot=message-scroller-content]:p-4 **:data-[slot=message-scroller-content]:pt-20! md:**:data-[slot=message-scroller-content]:p-6"
              />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Avatar */}
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
        >
          <NyraAvatar state={agentState || voiceState} />
        </motion.div>
      </div>

      {/* ── BOTTOM ZONE ───────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.3, ease: [0.16, 1, 0.3, 1] }}
        className="relative z-50 pb-4 md:pb-8"
      >
        <NyraControlDock
          state={agentState || voiceState}
          onEndCall={handleEndCall}
          onNavigateHome={handleNavigateHome}
          isChatOpen={isChatOpen}
          onToggleChat={() => setIsChatOpen(!isChatOpen)}
        />
      </motion.div>
    </section>
  );
}
