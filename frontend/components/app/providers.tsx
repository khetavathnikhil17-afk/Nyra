'use client';

import { ThemeProvider } from '@/components/app/theme-provider';
import { CommandPalette } from '@/components/command-palette/CommandPalette';
import { Toaster } from '@/components/ui/sonner';
import { AuthProvider } from '@/hooks/useAuth';

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
        {children}
        <CommandPalette />
        <Toaster position="bottom-right" richColors closeButton />
      </ThemeProvider>
    </AuthProvider>
  );
}
