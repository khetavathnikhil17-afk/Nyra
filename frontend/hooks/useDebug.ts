import * as React from 'react';
import { LogLevel, setLogLevel } from 'livekit-client';
import { useRoomContext } from '@livekit/components-react';

export const useDebugMode = (options: { logLevel?: LogLevel; enabled?: boolean } = {}) => {
  const room = useRoomContext();
  const logLevel = options.logLevel ?? 'debug';
  const enabled = options.enabled ?? true;

  React.useEffect(() => {
    if (!enabled) {
      setLogLevel('silent');
      return;
    }

    setLogLevel(logLevel ?? 'debug');

    const previousRoom = (window as unknown as Record<string, unknown>).__lk_room;
    (window as unknown as Record<string, unknown>).__lk_room = room;

    return () => {
      (window as unknown as Record<string, unknown>).__lk_room = previousRoom;
      setLogLevel('silent');
    };
  }, [room, enabled, logLevel]);
};
