'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowLeft, Menu } from 'lucide-react';
import { useConversation } from '@/hooks/useConversation';
import { ChatHeader } from './ChatHeader';
import { ChatInput } from './ChatInput';
import { ChatSidebar } from './ChatSidebar';
import { ContextPanel } from './ContextPanel';
import { MessageList } from './MessageList';
import { VoiceMode } from './VoiceMode';
import './chat.css';

export function ChatView() {
  const router = useRouter();
  const {
    conversations,
    activeId,
    activeConversation,
    setActiveId,
    messages,
    sending,
    sendMessage,
    createConversation,
    deleteConversation,
    voiceState,
    setVoiceState,
    context,
    bottomRef,
  } = useConversation();

  const [panelOpen, setPanelOpen] = useState(true);
  const [transcript, setTranscript] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleMicToggle = () => {
    if (voiceState === 'idle') {
      setVoiceState('listening');
    } else {
      setVoiceState('idle');
      setTranscript('');
    }
  };

  return (
    <div className="flex h-full w-full bg-[#060b18]">
      {/* Mobile sidebar overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <div
        className={`fixed inset-y-0 left-0 z-50 w-[280px] transform transition-transform duration-200 ease-[cubic-bezier(0.16,1,0.3,1)] lg:relative lg:z-auto lg:translate-x-0 ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'} `}
      >
        <ChatSidebar
          conversations={conversations}
          activeId={activeId}
          onSelect={(id) => {
            setActiveId(id);
            setSidebarOpen(false);
          }}
          onCreate={createConversation}
          onDelete={deleteConversation}
        />
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center border-b border-white/[0.04]">
          {/* Mobile menu button */}
          <button
            onClick={() => setSidebarOpen(true)}
            className="ml-4 flex size-8 items-center justify-center rounded-lg text-white/40 transition-colors duration-[180ms] hover:text-white/60 lg:hidden"
            aria-label="Open conversations"
          >
            <Menu className="size-4" />
          </button>
          <button
            onClick={() => router.push('/dashboard')}
            className="ml-2 flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] text-white/30 transition-colors duration-[180ms] hover:text-white/60"
          >
            <ArrowLeft className="size-3" />
            <span className="hidden sm:inline">Dashboard</span>
          </button>
          <div className="flex-1">
            <ChatHeader
              conversation={activeConversation}
              panelOpen={panelOpen}
              onTogglePanel={() => setPanelOpen((p) => !p)}
            />
          </div>
        </div>
        <MessageList messages={messages} bottomRef={bottomRef} />
        {voiceState !== 'idle' ? (
          <VoiceMode
            voiceState={voiceState}
            transcript={transcript}
            onStop={() => {
              setVoiceState('idle');
              setTranscript('');
            }}
          />
        ) : (
          <ChatInput onSend={sendMessage} onMicToggle={handleMicToggle} sending={sending} />
        )}
      </div>

      {/* Context panel - hidden on mobile */}
      <div className="hidden lg:block">
        <ContextPanel context={context} open={panelOpen} />
      </div>
    </div>
  );
}
