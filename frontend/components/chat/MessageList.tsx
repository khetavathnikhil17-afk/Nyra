'use client';

import { useEffect, useRef } from 'react';
import Image from 'next/image';
import type { Message } from '@/types/chat';
import { MessageItem } from './MessageItem';

interface MessageListProps {
  messages: Message[];
  bottomRef: React.RefObject<HTMLDivElement | null>;
}

export function MessageList({ messages, bottomRef }: MessageListProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const isNearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 200;
    if (isNearBottom) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, bottomRef]);

  return (
    <div ref={containerRef} className="flex-1 overflow-y-auto px-6 py-8">
      <div className="mx-auto max-w-[760px] space-y-10">
        {messages.length === 0 && (
          <div className="empty-fade flex h-[50vh] flex-col items-center justify-center">
            <Image
              src="/nyra-avatar.jpg"
              alt=""
              width={56}
              height={56}
              className="mb-5 rounded-2xl object-cover opacity-40"
            />
            <p className="text-[15px] text-white/30">Start a conversation</p>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={m.id} style={{ animationDelay: `${Math.min(i * 30, 150)}ms` }}>
            <MessageItem message={m} />
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
