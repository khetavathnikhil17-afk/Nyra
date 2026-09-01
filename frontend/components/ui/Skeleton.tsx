'use client';

import { cn } from '@/lib/shadcn/utils';

interface SkeletonProps {
  className?: string;
  count?: number;
}

export function Skeleton({ className, count = 1 }: SkeletonProps) {
  if (count > 1) {
    return (
      <div className="space-y-3">
        {Array.from({ length: count }).map((_, i) => (
          <div key={i} className={cn('skeleton h-4 w-full', className)} />
        ))}
      </div>
    );
  }
  return <div className={cn('skeleton h-4 w-full', className)} />;
}

export function SkeletonCard({ className }: { className?: string }) {
  return (
    <div className={cn('rounded-2xl border border-white/[0.04] bg-white/[0.02] p-5', className)}>
      <div className="skeleton mb-3 h-3 w-24" />
      <div className="skeleton mb-2 h-4 w-full" />
      <div className="skeleton mb-2 h-4 w-3/4" />
      <div className="skeleton h-4 w-1/2" />
    </div>
  );
}

export function SkeletonTimeline({ count = 4, className }: { count?: number; className?: string }) {
  return (
    <div className={cn('space-y-4', className)}>
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="flex items-start gap-4 px-4 py-4">
          <div className="skeleton size-9 shrink-0 rounded-xl" />
          <div className="flex-1 space-y-2">
            <div className="skeleton h-3.5 w-48" />
            <div className="skeleton h-3 w-full max-w-[320px]" />
            <div className="skeleton h-3 w-20" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function SkeletonChat({ count = 5, className }: { count?: number; className?: string }) {
  return (
    <div className={cn('space-y-4 px-4', className)}>
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className={`flex ${i % 2 === 0 ? 'justify-start' : 'justify-end'}`}>
          <div className={cn('skeleton rounded-2xl', i % 2 === 0 ? 'h-12 w-64' : 'h-10 w-48')} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonMemory({ count = 6, className }: { count?: number; className?: string }) {
  return (
    <div className={cn('grid grid-cols-2 gap-3', className)}>
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="rounded-2xl border border-white/[0.04] bg-white/[0.02] p-4">
          <div className="skeleton mb-3 size-8 rounded-lg" />
          <div className="skeleton mb-2 h-3 w-3/4" />
          <div className="skeleton h-2.5 w-full" />
          <div className="skeleton mt-1 h-2.5 w-1/2" />
        </div>
      ))}
    </div>
  );
}
