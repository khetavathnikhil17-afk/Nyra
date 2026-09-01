'use client';

import { useState } from 'react';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { toast } from 'sonner';
import { useAuth } from '@/hooks/useAuth';
import { ApiError, NetworkError } from '@/lib/utils';
import type { AuthMode } from '@/types/auth';

export function AuthCard() {
  const router = useRouter();
  const { login, register } = useAuth();
  const [mode, setMode] = useState<AuthMode>('signin');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [remember, setRemember] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const passwordStrength = getPasswordStrength(password);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      if (mode === 'signin') {
        await login(email, password, remember);
        router.push('/dashboard');
      } else {
        if (password !== confirm) {
          setError('Passwords do not match');
          setLoading(false);
          return;
        }
        await register(name, email, password);
        toast.success('Account created! Welcome to Nyra.');
        router.push('/onboarding');
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else if (err instanceof NetworkError) {
        setError(err.message);
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError(mode === 'signin' ? 'Invalid email or password' : 'Could not create account');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-card-in mx-auto w-full max-w-[400px] space-y-6">
      {/* Logo + Title */}
      <div className="space-y-3 text-center">
        <Image
          src="/nyra-avatar.jpg"
          alt=""
          width={48}
          height={48}
          className="mx-auto rounded-2xl object-cover"
        />
        <div className="space-y-1">
          <h1 className="font-serif text-[1.75rem] font-medium text-white/90">Welcome to Nyra</h1>
          <p className="text-[14px] text-white/35">Your conversations become memories.</p>
        </div>
      </div>

      {/* Form */}
      <form onSubmit={handleSubmit} className="space-y-4">
        {mode === 'signup' && (
          <div className="auth-fade-in">
            <label className="mb-1.5 block text-[11px] text-white/30">Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Your name"
              required
              className="w-full rounded-xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 text-[14px] text-white/80 transition-all duration-[180ms] placeholder:text-white/20 focus:border-[var(--nyra)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.1),0_0_16px_rgba(139,124,248,0.08)] focus:outline-none"
            />
          </div>
        )}

        <div>
          <label className="mb-1.5 block text-[11px] text-white/30">Email</label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            required
            className="w-full rounded-xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 text-[14px] text-white/80 transition-all duration-[180ms] placeholder:text-white/20 focus:border-[var(--nyra)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.1),0_0_16px_rgba(139,124,248,0.08)] focus:outline-none"
          />
        </div>

        <div>
          <label className="mb-1.5 block text-[11px] text-white/30">Password</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            required
            className="w-full rounded-xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 text-[14px] text-white/80 transition-all duration-[180ms] placeholder:text-white/20 focus:border-[var(--nyra)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.1),0_0_16px_rgba(139,124,248,0.08)] focus:outline-none"
          />
          {mode === 'signup' && password.length > 0 && (
            <div className="auth-fade-in mt-2 space-y-1">
              <div className="strength-bar">
                <div
                  className="strength-fill"
                  style={{
                    width: `${passwordStrength.score * 25}%`,
                    background: passwordStrength.color,
                  }}
                />
              </div>
              <span className="mt-1 block text-[10px] text-white/20">{passwordStrength.label}</span>
              <ul className="mt-1.5 space-y-0.5 text-[10px] text-white/20">
                <li className={password.length >= 12 ? 'text-green-400/50' : ''}>
                  At least 12 characters
                </li>
                <li className={/[A-Z]/.test(password) ? 'text-green-400/50' : ''}>
                  One uppercase letter
                </li>
                <li className={/[a-z]/.test(password) ? 'text-green-400/50' : ''}>
                  One lowercase letter
                </li>
                <li className={/[0-9]/.test(password) ? 'text-green-400/50' : ''}>One digit</li>
                <li className={/[^A-Za-z0-9]/.test(password) ? 'text-green-400/50' : ''}>
                  One special character
                </li>
              </ul>
            </div>
          )}
        </div>

        {mode === 'signup' && (
          <div className="auth-fade-in">
            <label className="mb-1.5 block text-[11px] text-white/30">Confirm Password</label>
            <input
              type="password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              placeholder="••••••••"
              required
              className="w-full rounded-xl border border-white/[0.06] bg-white/[0.03] px-4 py-3 text-[14px] text-white/80 transition-all duration-[180ms] placeholder:text-white/20 focus:border-[var(--nyra)]/30 focus:shadow-[0_0_0_1px_rgba(139,124,248,0.1),0_0_16px_rgba(139,124,248,0.08)] focus:outline-none"
            />
          </div>
        )}

        {mode === 'signin' && (
          <div className="flex items-center justify-between">
            <label className="flex items-center gap-2 text-[12px] text-white/35">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
                className="size-3.5 rounded border-white/10 bg-white/[0.04]"
              />
              Remember me
            </label>
            <button
              type="button"
              onClick={() => toast.info('Password reset coming soon')}
              className="text-[12px] text-white/30 transition-colors duration-[180ms] hover:text-white/50"
            >
              Forgot password?
            </button>
          </div>
        )}

        {error && (
          <p className="shake auth-fade-in text-center text-[12px] text-red-400/60">{error}</p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="flex w-full items-center justify-center rounded-xl bg-[#5090ff] py-3 text-[14px] font-medium text-white transition-all duration-[180ms] hover:bg-[#6aa0ff] active:scale-[0.98] disabled:opacity-40"
        >
          {loading ? <div className="spinner" /> : 'Continue'}
        </button>
      </form>

      {/* Divider */}
      <div className="flex items-center gap-3">
        <div className="h-px flex-1 bg-white/[0.06]" />
        <span className="text-[11px] text-white/20">or</span>
        <div className="h-px flex-1 bg-white/[0.06]" />
      </div>

      {/* Social */}
      <div className="space-y-2">
        <SocialButton provider="Google" />
        <SocialButton provider="GitHub" />
      </div>

      {/* Footer */}
      <p className="text-center text-[11px] leading-[1.6] text-white/20">
        By continuing you agree to the{' '}
        <span className="text-white/35">
          Terms
        </span>{' '}
        and{' '}
        <span className="text-white/35">
          Privacy Policy
        </span>
        .
      </p>

      {/* Toggle mode */}
      <p className="text-center text-[13px] text-white/30">
        {mode === 'signin' ? "Don't have an account?" : 'Already have an account?'}{' '}
        <button
          type="button"
          onClick={() => {
            setMode(mode === 'signin' ? 'signup' : 'signin');
            setError('');
          }}
          className="text-white/60 transition-colors duration-[180ms] hover:text-white/80"
        >
          {mode === 'signin' ? 'Create one' : 'Sign in'}
        </button>
      </p>
    </div>
  );
}

function SocialButton({ provider }: { provider: string }) {
  return (
    <button
      type="button"
      disabled
      className="flex w-full items-center justify-center gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.02] py-2.5 text-[13px] text-white/30 transition-all duration-[180ms] ease-[cubic-bezier(0.16,1,0.3,1)] opacity-50 cursor-not-allowed"
    >
      <svg className="size-4" viewBox="0 0 24 24" fill="currentColor">
        {provider === 'Google' ? (
          <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" />
        ) : (
          <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0 0 24 12c0-6.63-5.37-12-12-12z" />
        )}
      </svg>
      Continue with {provider}
    </button>
  );
}

function getPasswordStrength(pw: string): { score: number; label: string; color: string } {
  if (pw.length === 0) return { score: 0, label: '', color: 'transparent' };
  let score = 0;
  if (pw.length >= 8) score++;
  if (pw.length >= 12) score++;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score++;
  if (/[0-9]/.test(pw)) score++;
  if (/[^A-Za-z0-9]/.test(pw)) score++;

  if (score <= 1) return { score: 1, label: 'Weak', color: 'rgba(248,113,113,0.5)' };
  if (score <= 2) return { score: 2, label: 'Fair', color: 'rgba(251,191,36,0.4)' };
  if (score <= 3) return { score: 3, label: 'Good', color: 'rgba(96,165,250,0.4)' };
  return { score: 4, label: 'Strong', color: 'rgba(52,211,153,0.5)' };
}
