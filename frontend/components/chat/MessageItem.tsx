'use client';

import Image from 'next/image';
import { User } from 'lucide-react';
import type { Message } from '@/types/chat';

interface MessageItemProps {
  message: Message;
}

export function MessageItem({ message }: MessageItemProps) {
  const isUser = message.role === 'user';

  return (
    <div className={`message-enter flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div className={`flex max-w-[680px] gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
        <div
          className={`mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full ${
            isUser ? 'bg-white/[0.06]' : 'bg-white/[0.04]'
          }`}
        >
          {isUser ? (
            <User className="size-3 text-white/50" />
          ) : (
            <Image
              src="/nyra-avatar.jpg"
              alt=""
              width={16}
              height={16}
              className="rounded-md object-cover"
            />
          )}
        </div>

        <div className={`min-w-0 ${isUser ? 'text-right' : ''}`}>
          <div
            className={`mb-1.5 flex items-center gap-2 ${isUser ? 'justify-end' : 'justify-start'}`}
          >
            <span className="text-[11px] font-medium tracking-[0.04em] text-white/30 uppercase">
              {isUser ? 'You' : 'Nyra'}
            </span>
            <span className="text-[10px] text-white/15">
              {new Date(message.created_at).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit',
              })}
            </span>
          </div>

          <div
            className={`rounded-2xl px-5 py-3.5 text-[14px] leading-[1.7] ${
              isUser
                ? 'rounded-tr-md bg-white/[0.06] text-white/80'
                : 'rounded-tl-md bg-white/[0.03] text-white/70'
            }`}
          >
            {message.content || (
              <span className="inline-flex items-center gap-1.5 text-white/25">
                <span className="size-1 animate-pulse rounded-full bg-white/20" />
                <span className="size-1 animate-pulse rounded-full bg-white/20 [animation-delay:150ms]" />
                <span className="size-1 animate-pulse rounded-full bg-white/20 [animation-delay:300ms]" />
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
