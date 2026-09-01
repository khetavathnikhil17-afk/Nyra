import { type Room } from 'livekit-client';
import {
  RoomAudioRenderer,
  type RoomAudioRendererProps,
  SessionProvider,
  type SessionProviderProps,
  type UseSessionReturn,
} from '@livekit/components-react';

export type AgentSessionProviderProps = SessionProviderProps &
  RoomAudioRendererProps & {
    room?: Room;
    volume?: number;
    muted?: boolean;
    session: UseSessionReturn;
    children: React.ReactNode;
  };

function getStoredAudioSettings(): { volume?: number; muted?: boolean } {
  if (typeof document === 'undefined') return {};
  try {
    const saved = localStorage.getItem('nyra-audio-settings');
    if (saved) {
      const parsed = JSON.parse(saved);
      return {
        volume: parsed.outputVolume !== undefined ? parsed.outputVolume / 100 : undefined,
        muted: parsed.muted ?? undefined,
      };
    }
  } catch {
    // ignore
  }
  return {};
}

export function AgentSessionProvider({
  session,
  children,
  volume: volumeProp,
  muted: mutedProp,
  ...roomAudioRendererProps
}: AgentSessionProviderProps) {
  const stored = getStoredAudioSettings();
  const volume = volumeProp ?? stored.volume;
  const muted = mutedProp ?? stored.muted;

  return (
    <SessionProvider session={session}>
      {children}
      <RoomAudioRenderer volume={volume} muted={muted} {...roomAudioRendererProps} />
    </SessionProvider>
  );
}
