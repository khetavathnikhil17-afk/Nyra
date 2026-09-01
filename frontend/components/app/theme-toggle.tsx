'use client';

import { useTheme } from 'next-themes';
import { MonitorIcon, MoonIcon, SunIcon } from '@phosphor-icons/react';
import { cn } from '@/lib/shadcn/utils';

interface ThemeToggleProps {
  className?: string;
}

export function ThemeToggle({ className }: ThemeToggleProps) {
  const { theme, setTheme } = useTheme();

  return (
    <div
      className={cn(
        'glass flex w-full flex-row justify-end divide-x overflow-hidden rounded-full',
        className
      )}
    >
      <span className="sr-only">Color scheme toggle</span>
      <button
        type="button"
        onClick={() => setTheme('dark')}
        className="hover:text-gold cursor-pointer p-1.5 transition-colors duration-200"
      >
        <span className="sr-only">Enable dark color scheme</span>
        <MoonIcon
          suppressHydrationWarning
          size={14}
          weight="bold"
          className={cn(theme !== 'dark' && 'opacity-30')}
        />
      </button>
      <button
        type="button"
        onClick={() => setTheme('light')}
        className="hover:text-gold cursor-pointer p-1.5 transition-colors duration-200"
      >
        <span className="sr-only">Enable light color scheme</span>
        <SunIcon
          suppressHydrationWarning
          size={14}
          weight="bold"
          className={cn(theme !== 'light' && 'opacity-30')}
        />
      </button>
      <button
        type="button"
        onClick={() => setTheme('system')}
        className="hover:text-gold cursor-pointer p-1.5 transition-colors duration-200"
      >
        <span className="sr-only">Enable system color scheme</span>
        <MonitorIcon
          suppressHydrationWarning
          size={14}
          weight="bold"
          className={cn(theme !== 'system' && 'opacity-30')}
        />
      </button>
    </div>
  );
}
