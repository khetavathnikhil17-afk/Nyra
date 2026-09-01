'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  ArrowLeft,
  Bell,
  Brain,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Search,
  Settings,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { cn } from '@/lib/shadcn/utils';

const NAV_ITEMS: {
  href: string;
  label: string;
  icon: typeof LayoutDashboard;
  adminOnly?: boolean;
}[] = [
  { href: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/dashboard/chat', label: 'Chat', icon: MessageSquare },
  { href: '/dashboard/memory', label: 'Memory', icon: Brain },
  { href: '/dashboard/personality', label: 'Relationship', icon: Sparkles },
  { href: '/dashboard/activity', label: 'Activity', icon: Bell },
  { href: '/dashboard/settings', label: 'Settings', icon: Settings },
  { href: '/dashboard/admin', label: 'Admin', icon: Settings, adminOnly: true },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();

  const handleLogout = async () => {
    await logout();
    router.push('/login');
  };

  return (
    <aside className="border-border bg-sidebar/50 flex h-full w-60 flex-col border-r backdrop-blur-xl">
      {/* Brand & Return Home */}
      <div className="border-border flex items-center justify-between border-b px-4 py-3.5">
        <Link href="/" className="flex items-center gap-2.5 transition-opacity hover:opacity-80">
          <div className="gold-gradient flex size-7 items-center justify-center rounded-full">
            <span className="text-[10px] font-bold text-white">N</span>
          </div>
          <span className="font-serif text-[1.125rem] font-semibold tracking-[-0.01em]">Nyra</span>
        </Link>
        <Link
          href="/"
          className="flex items-center gap-1.5 rounded-lg border border-white/[0.08] bg-white/[0.04] px-2.5 py-1 text-[11px] font-medium text-white/60 transition-all hover:border-[#38bdf8]/40 hover:bg-[#38bdf8]/10 hover:text-white"
        >
          <ArrowLeft className="size-3" />
          <span>Home</span>
        </Link>
      </div>

      {/* Search */}
      <div className="px-3 pt-3">
        <button
          type="button"
          onClick={() => {
            window.dispatchEvent(
              new KeyboardEvent('keydown', { key: 'k', ctrlKey: true, bubbles: true })
            );
          }}
          className="flex w-full items-center gap-2.5 rounded-xl border border-white/[0.04] bg-white/[0.02] px-3.5 py-2 text-[12px] text-white/30 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] hover:border-white/[0.08] hover:text-white/50"
        >
          <Search className="size-3.5" />
          Search...
          <kbd className="ml-auto rounded border border-white/[0.06] bg-white/[0.02] px-1 py-0.5 text-[9px] text-white/15">
            \u2318K
          </kbd>
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-0.5 px-3 py-4">
        {NAV_ITEMS.map((item) => {
          if (item.adminOnly && !user?.is_admin) return null;
          const active =
            pathname === item.href ||
            (item.href !== '/dashboard' && pathname.startsWith(item.href));
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                'group flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-[13px] font-medium',
                'transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)]',
                'focus-visible:ring-offset-background focus-visible:ring-2 focus-visible:ring-[var(--nyra)]/50 focus-visible:ring-offset-1 focus-visible:outline-none',
                active
                  ? 'bg-gold-muted text-gold'
                  : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.04]'
              )}
            >
              <Icon
                className={cn(
                  'size-4 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)]',
                  'group-hover:scale-105',
                  active ? 'text-gold' : 'text-muted-foreground group-hover:text-foreground'
                )}
              />
              {item.label}
              {active && (
                <div className="bg-gold ml-auto size-1 rounded-full transition-all duration-[280ms] ease-[cubic-bezier(0.16,1,0.3,1)]" />
              )}
            </Link>
          );
        })}
      </nav>

      {/* User */}
      <div className="border-border border-t px-4 py-4">
        {user && (
          <div className="mb-3 flex items-center gap-2.5">
            <div className="bg-gold-muted flex size-7 items-center justify-center rounded-full">
              <span className="text-gold text-[10px] font-semibold">
                {user.username.charAt(0).toUpperCase()}
              </span>
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-[13px] leading-[1.4] font-medium">{user.username}</div>
              <div className="text-muted-foreground truncate text-[11px] leading-[1.4]">
                {user.email}
              </div>
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={handleLogout}
          className="text-muted-foreground hover:bg-destructive/10 hover:text-destructive flex w-full items-center gap-2 rounded-xl px-3.5 py-2 text-[13px] transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)]"
        >
          <LogOut className="size-4" />
          Sign out
        </button>
      </div>
    </aside>
  );
}
