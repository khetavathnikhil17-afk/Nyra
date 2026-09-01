'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { apiClient } from '@/lib/utils';
import type { CommandResult, RecentSearch } from '@/types/command-palette';
import './command-palette.css';

const RECENT_KEY = 'nyra-recent-searches';
const MAX_RECENT = 5;

export function CommandPalette() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);
  const [recentSearches, setRecentSearches] = useState<RecentSearch[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  // Load recent searches
  useEffect(() => {
    try {
      const stored = localStorage.getItem(RECENT_KEY);
      if (stored) setRecentSearches(JSON.parse(stored));
    } catch {}
  }, []);

  // Keyboard shortcut
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        setOpen((prev) => !prev);
      }
      if (e.key === 'Escape' && open) {
        setOpen(false);
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [open]);

  // Focus input when opened
  useEffect(() => {
    if (open) {
      setQuery('');
      setActiveIndex(0);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [open]);

  // Commands (always available)
  const commands: CommandResult[] = useMemo(
    () => [
      {
        id: 'new-conversation',
        category: 'commands',
        icon: '\u2728',
        title: 'Start New Conversation',
        shortcut: '\u2318N',
        action: () => {
          router.push('/dashboard/chat');
          setOpen(false);
        },
      },
      {
        id: 'open-memory',
        category: 'commands',
        icon: '\u{1F9E0}',
        title: 'Open Memory Dashboard',
        action: () => {
          router.push('/dashboard/memory');
          setOpen(false);
        },
      },
      {
        id: 'open-relationship',
        category: 'commands',
        icon: '\u2764\uFE0F',
        title: 'Open Relationship Page',
        action: () => {
          router.push('/dashboard/personality');
          setOpen(false);
        },
      },
      {
        id: 'open-settings',
        category: 'commands',
        icon: '\u2699\uFE0F',
        title: 'Open Settings',
        action: () => {
          router.push('/dashboard/settings');
          setOpen(false);
        },
      },
      {
        id: 'voice-mode',
        category: 'commands',
        icon: '\u{1F3A4}',
        title: 'Start Voice Mode',
        action: () => {
          router.push('/dashboard/chat');
          setOpen(false);
        },
      },
      {
        id: 'search-memories',
        category: 'commands',
        icon: '\u{1F50D}',
        title: 'Search Memories',
        action: () => {
          router.push('/dashboard/memory');
          setOpen(false);
        },
      },
      {
        id: 'export-conversations',
        category: 'commands',
        icon: '\u{1F4E4}',
        title: 'Export Conversations',
        action: () => {
          router.push('/dashboard/settings');
          setOpen(false);
        },
      },
      {
        id: 'clear-chat',
        category: 'commands',
        icon: '\u{1F5D1}\uFE0F',
        title: 'Clear Current Chat',
        action: () => {
          router.push('/dashboard/chat');
          setOpen(false);
        },
      },
    ],
    [router]
  );

  // Fetch dynamic results
  const [conversations, setConversations] = useState<{ id: string; title: string }[]>([]);
  const [memories, setMemories] = useState<{ id: string; content: string; category?: string }[]>(
    []
  );

  useEffect(() => {
    if (!open) return;
    apiClient
      .get<{ agents: { id: string; title: string }[] }>('/api/v1/agents')
      .then((res) => setConversations(res.agents ?? []))
      .catch(() => {});
    apiClient
      .get<{ memories: { id: string; content: string; category?: string }[] }>(
        '/api/v1/memory?limit=100'
      )
      .then((res) => setMemories(res.memories ?? []))
      .catch(() => {});
  }, [open]);

  // Search results
  const results = useMemo(() => {
    const q = query.toLowerCase().trim();
    if (!q) return [];

    const matched: CommandResult[] = [];

    // Search conversations
    conversations.forEach((c) => {
      if (c.title.toLowerCase().includes(q)) {
        matched.push({
          id: `conv-${c.id}`,
          category: 'conversations',
          icon: '\u{1F4AC}',
          title: c.title,
          subtitle: 'Conversation',
          action: () => {
            router.push('/dashboard/chat');
            setOpen(false);
          },
        });
      }
    });

    // Search memories
    memories.forEach((m) => {
      if (m.content.toLowerCase().includes(q)) {
        matched.push({
          id: `mem-${m.id}`,
          category: 'memories',
          icon: '\u{1F4DD}',
          title: m.content.slice(0, 60) + (m.content.length > 60 ? '...' : ''),
          subtitle: m.category ?? 'Memory',
          action: () => {
            router.push('/dashboard/memory');
            setOpen(false);
          },
        });
      }
    });

    // Search commands
    commands.forEach((cmd) => {
      if (cmd.title.toLowerCase().includes(q) || cmd.category.toLowerCase().includes(q)) {
        matched.push(cmd);
      }
    });

    // Settings shortcuts
    const settingsItems: CommandResult[] = [
      {
        id: 'set-voice',
        category: 'settings',
        icon: '\u{1F399}\uFE0F',
        title: 'Voice Settings',
        action: () => {
          router.push('/dashboard/settings');
          setOpen(false);
        },
      },
      {
        id: 'set-privacy',
        category: 'settings',
        icon: '\u{1F512}',
        title: 'Privacy Settings',
        action: () => {
          router.push('/dashboard/settings');
          setOpen(false);
        },
      },
      {
        id: 'set-appearance',
        category: 'settings',
        icon: '\u{1F3A8}',
        title: 'Appearance Settings',
        action: () => {
          router.push('/dashboard/settings');
          setOpen(false);
        },
      },
      {
        id: 'set-notifications',
        category: 'settings',
        icon: '\u{1F514}',
        title: 'Notification Settings',
        action: () => {
          router.push('/dashboard/settings');
          setOpen(false);
        },
      },
    ];
    settingsItems.forEach((s) => {
      if (s.title.toLowerCase().includes(q)) matched.push(s);
    });

    return matched;
  }, [query, conversations, memories, commands, router]);

  // Recent searches (shown when input empty)
  const recentResults = useMemo(() => {
    if (query.trim()) return [];
    return recentSearches.map((r) => ({
      id: `recent-${r.timestamp}`,
      category: 'commands' as const,
      icon: '\u23F3',
      title: r.query,
      subtitle: 'Recent search',
      action: () => {
        setQuery(r.query);
      },
    }));
  }, [query, recentSearches]);

  const displayResults = query.trim() ? results : recentResults;

  // Group results by category
  const grouped = useMemo(() => {
    const map = new Map<string, CommandResult[]>();
    displayResults.forEach((r) => {
      const cat = r.category;
      if (!map.has(cat)) map.set(cat, []);
      map.get(cat)!.push(r);
    });
    return map;
  }, [displayResults]);

  const flatResults = useMemo(() => displayResults, [displayResults]);

  // Save recent search
  const saveRecent = useCallback(
    (q: string) => {
      if (!q.trim()) return;
      const updated = [
        { query: q, timestamp: Date.now() },
        ...recentSearches.filter((r) => r.query !== q),
      ].slice(0, MAX_RECENT);
      setRecentSearches(updated);
      try {
        localStorage.setItem(RECENT_KEY, JSON.stringify(updated));
      } catch {}
    },
    [recentSearches]
  );

  // Keyboard navigation
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActiveIndex((i) => Math.min(i + 1, flatResults.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActiveIndex((i) => Math.max(i - 1, 0));
    } else if (e.key === 'Enter' && flatResults[activeIndex]) {
      e.preventDefault();
      saveRecent(query);
      flatResults[activeIndex].action();
    }
  };

  // Scroll active item into view
  useEffect(() => {
    const el = listRef.current?.querySelector(`[data-index="${activeIndex}"]`);
    el?.scrollIntoView({ block: 'nearest' });
  }, [activeIndex]);

  // Reset active index on query change
  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  if (!open) return null;

  const CATEGORY_LABELS: Record<string, string> = {
    conversations: 'Conversations',
    memories: 'Memories',
    commands: 'Commands',
    settings: 'Settings',
  };

  let globalIndex = -1;

  return (
    <div className="cp-fade-in fixed inset-0 z-[100] flex items-start justify-center pt-[15vh]">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={() => setOpen(false)}
      />

      {/* Palette */}
      <div className="cp-scale-in relative z-10 flex w-full max-w-[680px] flex-col overflow-hidden rounded-2xl border border-white/[0.06] bg-[#0d1117]/95 shadow-2xl backdrop-blur-xl">
        {/* Search Input */}
        <div className="flex items-center gap-3 border-b border-white/[0.04] px-5 py-4">
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="shrink-0 text-white/25"
          >
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4.35-4.35" />
          </svg>
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Search conversations, memories or run a command..."
            className="flex-1 bg-transparent text-[15px] text-white/80 placeholder:text-white/20 focus:outline-none"
          />
          <kbd className="shrink-0 rounded-md border border-white/[0.06] bg-white/[0.03] px-1.5 py-0.5 text-[10px] text-white/20">
            ESC
          </kbd>
        </div>

        {/* Results */}
        <div ref={listRef} className="max-h-[380px] overflow-y-auto p-2">
          {flatResults.length === 0 && query.trim() ? (
            <div className="py-12 text-center">
              <p className="text-[14px] text-white/30">No matching results</p>
              <p className="mt-1 text-[12px] text-white/15">
                Try searching for conversations, memories or commands.
              </p>
            </div>
          ) : (
            Array.from(grouped.entries()).map(([cat, items]) => (
              <div key={cat} className="mb-2">
                <div className="mb-1 px-3 py-1.5">
                  <span className="text-[10px] font-medium tracking-[0.06em] text-white/20 uppercase">
                    {CATEGORY_LABELS[cat] ?? cat}
                  </span>
                </div>
                {items.map((item) => {
                  globalIndex++;
                  const idx = globalIndex;
                  const isActive = activeIndex === idx;
                  return (
                    <button
                      key={item.id}
                      data-index={idx}
                      onClick={() => {
                        saveRecent(query);
                        item.action();
                      }}
                      onMouseEnter={() => setActiveIndex(idx)}
                      className={`cp-result-in flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors duration-100 ${
                        isActive
                          ? 'bg-white/[0.06] text-white/80'
                          : 'text-white/50 hover:bg-white/[0.03]'
                      }`}
                      style={{ animationDelay: `${idx * 20}ms` }}
                    >
                      <span className="flex size-7 shrink-0 items-center justify-center rounded-lg bg-white/[0.04] text-[13px]">
                        {item.icon}
                      </span>
                      <div className="min-w-0 flex-1">
                        <span className="block truncate text-[13px] font-medium">{item.title}</span>
                        {item.subtitle && (
                          <span className="block truncate text-[11px] text-white/20">
                            {item.subtitle}
                          </span>
                        )}
                      </div>
                      {item.shortcut && (
                        <kbd className="shrink-0 rounded border border-white/[0.06] bg-white/[0.02] px-1.5 py-0.5 text-[10px] text-white/15">
                          {item.shortcut}
                        </kbd>
                      )}
                    </button>
                  );
                })}
              </div>
            ))
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between border-t border-white/[0.04] px-4 py-2.5">
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-1 text-[10px] text-white/15">
              <kbd className="rounded border border-white/[0.06] bg-white/[0.02] px-1 py-0.5">
                \u2191\u2193
              </kbd>
              navigate
            </span>
            <span className="flex items-center gap-1 text-[10px] text-white/15">
              <kbd className="rounded border border-white/[0.06] bg-white/[0.02] px-1 py-0.5">
                \u23CE
              </kbd>
              select
            </span>
            <span className="flex items-center gap-1 text-[10px] text-white/15">
              <kbd className="rounded border border-white/[0.06] bg-white/[0.02] px-1 py-0.5">
                esc
              </kbd>
              close
            </span>
          </div>
          {query.trim() && (
            <button
              onClick={() => {
                setQuery('');
                inputRef.current?.focus();
              }}
              className="text-[10px] text-white/15 transition-colors hover:text-white/30"
            >
              Clear
            </button>
          )}
          {!query.trim() && recentSearches.length > 0 && (
            <button
              onClick={() => {
                setRecentSearches([]);
                try {
                  localStorage.removeItem(RECENT_KEY);
                } catch {}
              }}
              className="text-[10px] text-white/15 transition-colors hover:text-white/30"
            >
              Clear history
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
