'use client';

import { useRouter } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';
import { SkeletonMemory } from '@/components/ui/Skeleton';
import { useMemory } from '@/hooks/useMemory';
import { MemoryCategories } from './MemoryCategories';
import { MemoryDetailPanel } from './MemoryDetailPanel';
import { MemorySearch } from './MemorySearch';
import { MemoryStats } from './MemoryStats';
import { MemoryTimeline } from './MemoryTimeline';
import { RelationshipGraph } from './RelationshipGraph';
import { TodaysLearning } from './TodaysLearning';
import './memory.css';

export function MemoryView() {
  const router = useRouter();
  const {
    memories,
    loading,
    search,
    setSearch,
    activeCategory,
    setActiveCategory,
    selectedMemory,
    setSelectedMemory,
    stats,
    todaysMemories,
    grouped,
    togglePin,
    deleteMemory,
  } = useMemory();

  return (
    <div className="mx-auto max-w-[1100px] space-y-8">
      {/* Header */}
      <div className="space-y-1">
        <button
          onClick={() => router.push('/dashboard')}
          className="mb-4 flex items-center gap-1.5 text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/60"
        >
          <ArrowLeft className="size-3" />
          Back to Dashboard
        </button>
        <h1 className="font-serif text-[2rem] leading-[1.15] font-semibold tracking-[-0.025em]">
          <span className="gold-text">Your Memory</span>
        </h1>
        <p className="text-[14px] leading-[1.6] text-white/50">
          Everything Nyra has learned, remembered and connected.
        </p>
      </div>

      {/* Stats */}
      <MemoryStats stats={stats} />

      {/* Two-column layout */}
      <div className="flex flex-col gap-6 lg:flex-row lg:gap-8">
        {/* Left: Categories */}
        <div className="w-full shrink-0 lg:w-[200px]">
          <MemorySearch value={search} onChange={setSearch} />
          <div className="mt-4">
            <MemoryCategories
              grouped={grouped}
              activeCategory={activeCategory}
              onSelectCategory={setActiveCategory}
            />
          </div>
          <div className="mt-6 hidden lg:block">
            <RelationshipGraph memories={memories} />
          </div>
        </div>

        {/* Center: Timeline */}
        <div className="min-w-0 flex-1">
          <TodaysLearning memories={todaysMemories} />
          <div className="mt-6">
            {loading ? (
              <SkeletonMemory count={6} />
            ) : (
              <MemoryTimeline
                grouped={grouped}
                selectedMemory={selectedMemory}
                onSelect={setSelectedMemory}
                onTogglePin={togglePin}
              />
            )}
          </div>
        </div>
      </div>

      {/* Detail Panel (overlay) */}
      {selectedMemory && (
        <div className="fixed inset-0 z-50 flex">
          <div
            className="flex-1 bg-black/20 backdrop-blur-sm"
            onClick={() => setSelectedMemory(null)}
          />
          <div className="w-full max-w-md sm:max-w-lg">
            <MemoryDetailPanel
              memory={selectedMemory}
              allMemories={memories}
              onClose={() => setSelectedMemory(null)}
              onTogglePin={togglePin}
              onDelete={deleteMemory}
            />
          </div>
        </div>
      )}
    </div>
  );
}
