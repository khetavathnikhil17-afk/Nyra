'use client';

import { useRouter } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';
import { BackgroundScene } from '@/components/app/background-scene';
import { AuthCard } from './AuthCard';
import './auth.css';

export function AuthView() {
  const router = useRouter();

  return (
    <div className="relative flex min-h-svh w-full items-center justify-center overflow-hidden">
      <BackgroundScene />
      <main className="relative z-10 w-full max-w-[400px] px-6">
        <button
          onClick={() => router.push('/')}
          className="mb-6 flex items-center gap-1.5 text-[12px] text-white/50 transition-colors duration-[180ms] hover:text-white/80"
        >
          <ArrowLeft className="size-3" />
          Back to Home
        </button>
        <AuthCard />
      </main>
    </div>
  );
}
