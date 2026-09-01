import { cache } from 'react';
import { TokenSource } from 'livekit-client';
import { APP_CONFIG_DEFAULTS } from '@/app-config';
import type { AppConfig } from '@/app-config';

export const CONFIG_ENDPOINT = process.env.NEXT_PUBLIC_APP_CONFIG_ENDPOINT;
export const SANDBOX_ID = process.env.SANDBOX_ID;
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';
export const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? 'ws://localhost:8000';

export interface SandboxConfig {
  [key: string]:
    | { type: 'string'; value: string }
    | { type: 'number'; value: number }
    | { type: 'boolean'; value: boolean }
    | null;
}

export interface ApiClient {
  get<T>(path: string, options?: RequestInit): Promise<T>;
  post<T>(path: string, body?: unknown, options?: RequestInit): Promise<T>;
  put<T>(path: string, body?: unknown, options?: RequestInit): Promise<T>;
  delete<T>(path: string, options?: RequestInit): Promise<T>;
}

const REQUEST_TIMEOUT_MS = 30_000;

function getAuthToken(): string | null {
  if (typeof document === 'undefined') return null;
  return (
    document.cookie
      .split('; ')
      .find((row) => row.startsWith('access_token='))
      ?.split('=')[1] ?? null
  );
}

function getHeaders(extra?: HeadersInit): HeadersInit {
  const headers = new Headers(extra);
  headers.set('Content-Type', 'application/json');
  const token = getAuthToken();
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  return headers;
}

function withTimeout(signal: AbortSignal | null | undefined): {
  signal: AbortSignal;
  cleanup: () => void;
} {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  if (signal) {
    signal.addEventListener('abort', () => controller.abort());
  }

  return {
    signal: controller.signal,
    cleanup: () => clearTimeout(timer),
  };
}

async function parseErrorResponse(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body === 'object' && body !== null) {
      if (typeof body.detail === 'string') return body.detail;
      if (typeof body.detail === 'object' && body.detail !== null) {
        if (typeof body.detail.message === 'string') return body.detail.message;
        if (Array.isArray(body.detail)) {
          return body.detail.map((d: { msg?: string }) => d.msg ?? String(d)).join('; ');
        }
        return JSON.stringify(body.detail);
      }
      if (typeof body.message === 'string') return body.message;
    }
  } catch {
    // response wasn't JSON
  }
  return `Request failed (${res.status} ${res.statusText})`;
}

class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

class NetworkError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'NetworkError';
  }
}

export { ApiError, NetworkError };

export const apiClient: ApiClient = {
  async get<T>(path: string, options?: RequestInit) {
    const { signal, cleanup } = withTimeout(options?.signal);
    try {
      const res = await fetch(`${API_URL}${path}`, {
        ...options,
        headers: getHeaders(options?.headers),
        signal,
      });
      if (!res.ok) {
        const message = await parseErrorResponse(res);
        throw new ApiError(message, res.status);
      }
      return res.json() as Promise<T>;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new NetworkError('Request timed out. Please check your connection.');
      }
      if (err instanceof TypeError && err.message.includes('fetch')) {
        throw new NetworkError('Unable to connect to server. Please try again.');
      }
      throw new NetworkError('Network error. Please check your connection.');
    } finally {
      cleanup();
    }
  },
  async post<T>(path: string, body?: unknown, options?: RequestInit) {
    const { signal, cleanup } = withTimeout(options?.signal);
    try {
      const res = await fetch(`${API_URL}${path}`, {
        method: 'POST',
        ...options,
        headers: getHeaders(options?.headers),
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal,
      });
      if (!res.ok) {
        const message = await parseErrorResponse(res);
        throw new ApiError(message, res.status);
      }
      return res.json() as Promise<T>;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new NetworkError('Request timed out. Please check your connection.');
      }
      if (err instanceof TypeError && err.message.includes('fetch')) {
        throw new NetworkError('Unable to connect to server. Please try again.');
      }
      throw new NetworkError('Network error. Please check your connection.');
    } finally {
      cleanup();
    }
  },
  async put<T>(path: string, body?: unknown, options?: RequestInit) {
    const { signal, cleanup } = withTimeout(options?.signal);
    try {
      const res = await fetch(`${API_URL}${path}`, {
        method: 'PUT',
        ...options,
        headers: getHeaders(options?.headers),
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal,
      });
      if (!res.ok) {
        const message = await parseErrorResponse(res);
        throw new ApiError(message, res.status);
      }
      return res.json() as Promise<T>;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new NetworkError('Request timed out. Please check your connection.');
      }
      if (err instanceof TypeError && err.message.includes('fetch')) {
        throw new NetworkError('Unable to connect to server. Please try again.');
      }
      throw new NetworkError('Network error. Please check your connection.');
    } finally {
      cleanup();
    }
  },
  async delete<T>(path: string, options?: RequestInit) {
    const { signal, cleanup } = withTimeout(options?.signal);
    try {
      const res = await fetch(`${API_URL}${path}`, {
        method: 'DELETE',
        ...options,
        headers: getHeaders(options?.headers),
        signal,
      });
      if (!res.ok) {
        const message = await parseErrorResponse(res);
        throw new ApiError(message, res.status);
      }
      if (res.status === 204 || res.headers.get('content-length') === '0') {
        return undefined as T;
      }
      return res.json() as Promise<T>;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new NetworkError('Request timed out. Please check your connection.');
      }
      if (err instanceof TypeError && err.message.includes('fetch')) {
        throw new NetworkError('Unable to connect to server. Please try again.');
      }
      throw new NetworkError('Network error. Please check your connection.');
    } finally {
      cleanup();
    }
  },
};

/**
 * Format a timestamp as a human-readable "time ago" string.
 * e.g. "5 minutes ago", "2 hours ago", "3 days ago"
 */
export function formatTimeAgo(timestamp: number): string {
  const seconds = Math.floor((Date.now() - timestamp) / 1000);
  if (seconds < 60) return 'just now';
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days === 1) return 'yesterday';
  if (days < 7) return `${days}d ago`;
  const weeks = Math.floor(days / 7);
  if (weeks < 4) return `${weeks}w ago`;
  const months = Math.floor(days / 30);
  if (months < 12) return `${months}mo ago`;
  const years = Math.floor(months / 12);
  return `${years}y ago`;
}

/**
 * Format a future timestamp as a human-readable relative string.
 * e.g. "in 2 days", "in 5 hours"
 */
export function formatTimeUntil(timestamp: number): string {
  const seconds = Math.floor((timestamp - Date.now()) / 1000);
  if (seconds <= 0) return 'now';
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `in ${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `in ${hours}h`;
  const days = Math.floor(hours / 24);
  if (days === 1) return 'tomorrow';
  if (days < 7) return `in ${days}d`;
  const weeks = Math.floor(days / 7);
  return `in ${weeks}w`;
}

/**
 * Get the app configuration
 * @param headers - The headers of the request
 * @returns The app configuration
 *
 * @note React will invalidate the cache for all memoized functions for each server request.
 * https://react.dev/reference/react/cache#caveats
 */
export const getAppConfig = cache(async (headers: Headers): Promise<AppConfig> => {
  if (CONFIG_ENDPOINT) {
    const sandboxId = SANDBOX_ID ?? headers.get('x-sandbox-id') ?? '';

    try {
      if (!sandboxId) {
        throw new Error('Sandbox ID is required');
      }

      const response = await fetch(CONFIG_ENDPOINT, {
        cache: 'no-store',
        headers: { 'X-Sandbox-ID': sandboxId },
      });

      if (response.ok) {
        const remoteConfig: SandboxConfig = await response.json();

        const config: AppConfig = { ...APP_CONFIG_DEFAULTS, sandboxId };

        for (const [key, entry] of Object.entries(remoteConfig)) {
          if (entry === null) continue;
          // Only include app config entries that are declared in defaults and, if set,
          // share the same primitive type as the default value.
          if (
            (key in APP_CONFIG_DEFAULTS &&
              APP_CONFIG_DEFAULTS[key as keyof AppConfig] === undefined) ||
            (typeof config[key as keyof AppConfig] === entry.type &&
              typeof config[key as keyof AppConfig] === typeof entry.value)
          ) {
            // @ts-expect-error I'm not sure quite how to appease TypeScript, but we've thoroughly checked types above
            config[key as keyof AppConfig] = entry.value as AppConfig[keyof AppConfig];
          }
        }

        return config;
      } else {
        console.error(
          `ERROR: querying config endpoint failed with status ${response.status}: ${response.statusText}`
        );
      }
    } catch (error) {
      console.error('ERROR: getAppConfig() - lib/utils.ts', error);
    }
  }

  return APP_CONFIG_DEFAULTS;
});

/**
 * Get styles for the app
 * @param appConfig - The app configuration
 * @returns A string of styles
 */
export function getStyles(appConfig: AppConfig) {
  const { accent, accentDark } = appConfig;

  return [
    accent
      ? `:root { --primary: ${accent}; --primary-hover: color-mix(in srgb, ${accent} 80%, #000); }`
      : '',
    accentDark
      ? `.dark { --primary: ${accentDark}; --primary-hover: color-mix(in srgb, ${accentDark} 80%, #000); }`
      : '',
  ]
    .filter(Boolean)
    .join('\n');
}

/**
 * Get a token source for a sandboxed LiveKit session
 * @param appConfig - The app configuration
 * @returns A token source for a sandboxed LiveKit session
 */
export function getSandboxTokenSource(appConfig: AppConfig) {
  return TokenSource.custom(async () => {
    const url = new URL(process.env.NEXT_PUBLIC_CONN_DETAILS_ENDPOINT!, window.location.origin);
    const sandboxId = appConfig.sandboxId ?? '';
    const roomConfig = appConfig.agentName
      ? {
          agents: [{ agent_name: appConfig.agentName }],
        }
      : undefined;

    try {
      const res = await fetch(url.toString(), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Sandbox-Id': sandboxId,
        },
        body: JSON.stringify({
          room_config: roomConfig,
        }),
      });

      if (!res.ok) {
        const body = await res.text();
        throw new Error(`Token generation failed: ${res.status} ${body}`);
      }

      return await res.json();
    } catch (error) {
      if (error instanceof Error && error.message.includes('Token generation failed')) {
        throw error;
      }
      console.error('Error fetching connection details:', error);
      throw new Error('Unable to connect to the voice session. Please try again.');
    }
  });
}
