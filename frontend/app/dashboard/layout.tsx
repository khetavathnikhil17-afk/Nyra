'use client';

import { useEffect, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { Sidebar } from '@/components/app/sidebar';
import { PageTransition } from '@/components/ui/Transitions';
import { useAuth } from '@/hooks/useAuth';

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const isChat = pathname === '/dashboard/chat';
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    if (!isLoading && !user) {
      router.push('/login');
    }
  }, [user, isLoading, router]);

  // Close sidebar on route change
  useEffect(() => {
    setSidebarOpen(false);
  }, [pathname]);

  if (isLoading) {
    return (
      <div className="bg-background flex h-svh items-center justify-center">
        <div className="space-y-4 text-center">
          <div className="gold-gradient mx-auto flex size-12 items-center justify-center rounded-full shadow-md">
            <span className="text-lg font-bold text-white">N</span>
          </div>
          <div className="border-gold size-5 animate-spin rounded-full border-2 border-t-transparent" />
        </div>
      </div>
    );
  }

  if (!user) return null;

  if (isChat) {
    return <div className="flex h-svh overflow-hidden">{children}</div>;
  }

  return (
    <div className="bg-background flex h-svh overflow-hidden">
      {/* Mobile sidebar overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
          onKeyDown={(e) => e.key === 'Escape' && setSidebarOpen(false)}
          role="button"
          tabIndex={-1}
          aria-label="Close menu"
        />
      )}

      {/* Sidebar - hidden on mobile, visible on lg+ */}
      <div
        className={`fixed inset-y-0 left-0 z-50 w-60 transform transition-transform duration-200 ease-[cubic-bezier(0.16,1,0.3,1)] lg:relative lg:z-auto lg:translate-x-0 ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'} `}
      >
        <Sidebar />
      </div>

      <main className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
        {/* Mobile menu button */}
        <button
          onClick={() => setSidebarOpen(true)}
          className="fixed top-4 left-4 z-30 flex size-9 items-center justify-center rounded-lg border border-white/[0.06] bg-white/[0.03] text-white/50 backdrop-blur-xl transition-colors duration-[180ms] hover:text-white/70 focus-visible:ring-2 focus-visible:ring-[#38bdf8]/50 focus-visible:outline-none lg:hidden"
          aria-label="Open menu"
        >
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <line x1="3" y1="6" x2="21" y2="6" />
            <line x1="3" y1="12" x2="21" y2="12" />
            <line x1="3" y1="18" x2="21" y2="18" />
          </svg>
        </button>

        <PageTransition>{children}</PageTransition>
      </main>
    </div>
  );
}
