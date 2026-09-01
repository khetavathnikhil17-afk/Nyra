'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { AuthView } from '@/components/auth/AuthView';
import { useAuth } from '@/hooks/useAuth';

export default function RegisterPage() {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && user) {
      router.replace('/dashboard');
    }
  }, [user, isLoading, router]);

  if (isLoading) {
    return (
      <div className="bg-background flex h-svh items-center justify-center">
        <div className="gold-gradient mx-auto flex size-12 items-center justify-center rounded-full shadow-md">
          <span className="text-lg font-bold text-white">N</span>
        </div>
        <div className="border-gold ml-3 size-5 animate-spin rounded-full border-2 border-t-transparent" />
      </div>
    );
  }

  if (user) return null;

  return <AuthView />;
}
