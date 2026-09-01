'use client';

import { useState } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { LogOut, MessageSquarePlus, Search, Trash2 } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import type { Conversation } from '@/types/chat';

interface ChatSidebarProps {
  conversations: Conversation[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onCreate: () => void;
  onDelete: (id: string) => void;
}

export function ChatSidebar({
  conversations,
  activeId,
  onSelect,
  onCreate,
  onDelete,
}: ChatSidebarProps) {
  const router = useRouter();
  const { user, logout } = useAuth();
  const [search, setSearch] = useState('');

  const handleLogout = async () => {
    await logout();
    router.push('/login');
  };

  const filtered = conversations.filter((c) =>
    c.title.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <aside className="sidebar-enter flex h-full w-[280px] shrink-0 flex-col border-r border-white/[0.04] bg-[#0a0e1a]/80 backdrop-blur-xl">
      <div className="flex items-center justify-between border-b border-white/[0.04] px-5 py-4">
        <div className="flex items-center gap-2.5">
          <Image
            src="/nyra-avatar.jpg"
            alt=""
            width={28}
            height={28}
            className="rounded-lg object-cover"
          />
          <span className="font-serif text-[1.05rem] font-medium tracking-[-0.01em] text-white/90">
            Nyra
          </span>
        </div>
        <Link
          href="/dashboard"
          className="text-[11px] text-white/40 transition-colors duration-[180ms] hover:text-white/70"
        >
          Dashboard
        </Link>
      </div>

      <div className="px-3 pt-4 pb-2">
        <button
          type="button"
          onClick={onCreate}
          className="flex w-full items-center gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.03] px-3.5 py-2.5 text-[13px] text-white/60 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:border-white/[0.1] hover:text-white/80"
        >
          <MessageSquarePlus className="size-4" />
          New conversation
        </button>
      </div>

      <div className="px-3 pb-2">
        <div className="flex items-center gap-2 rounded-xl border border-white/[0.04] bg-white/[0.02] px-3 py-2">
          <Search className="size-3.5 text-white/30" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search..."
            aria-label="Search conversations"
            className="flex-1 bg-transparent text-[12px] text-white/70 placeholder:text-white/25 focus:outline-none"
          />
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-1">
        {filtered.length === 0 ? (
          <div className="px-3 py-8 text-center">
            <p className="text-[12px] text-white/25">No conversations</p>
          </div>
        ) : (
          <div className="space-y-0.5">
            {filtered.map((c) => (
              <div
                key={c.id}
                className={`group flex items-center gap-2 rounded-xl px-3 py-2.5 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] ${
                  activeId === c.id
                    ? 'bg-white/[0.06] text-white/90'
                    : 'text-white/45 hover:bg-white/[0.03] hover:text-white/70'
                }`}
              >
                <button
                  onClick={() => onSelect(c.id)}
                  className="min-w-0 flex-1 text-left focus-visible:rounded focus-visible:ring-1 focus-visible:ring-white/20 focus-visible:outline-none"
                >
                  <div className="truncate text-[13px] leading-[1.4]">{c.title || 'Untitled'}</div>
                </button>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onDelete(c.id);
                  }}
                  className="size-5 shrink-0 items-center justify-center rounded-md text-white/0 transition-all duration-[120ms] group-hover:flex hover:bg-white/[0.06] hover:text-white/50 focus-visible:text-white/50 focus-visible:outline-none"
                  aria-label={`Delete ${c.title || 'conversation'}`}
                >
                  <Trash2 className="size-3" />
                </button>
              </div>
            ))}
          </div>
        )}
      </nav>

      <div className="border-t border-white/[0.04] px-4 py-3.5">
        {user && (
          <div className="mb-2.5 flex items-center gap-2.5">
            <div className="flex size-7 items-center justify-center rounded-full bg-white/[0.06]">
              <span className="text-[10px] font-medium text-white/60">
                {user.username.charAt(0).toUpperCase()}
              </span>
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-[12px] font-medium text-white/70">{user.username}</div>
              <div className="truncate text-[10px] text-white/30">{user.email}</div>
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-[12px] text-white/35 transition-colors duration-[180ms] hover:bg-white/[0.04] hover:text-white/60"
        >
          <LogOut className="size-3.5" />
          Sign out
        </button>
      </div>
    </aside>
  );
}
