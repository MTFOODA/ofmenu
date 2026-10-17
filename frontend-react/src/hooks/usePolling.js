/**
 * src/hooks/usePolling.js
 * ---------------------------------------------------------------------------
 * Preserves the legacy live-refresh behaviour (orders pages poll every 8s)
 * with a React-friendly implementation: setInterval + cleanup on unmount,
 * paused while the tab is hidden so it never overloads the API.
 */
import { useEffect, useRef } from 'react';

export function usePolling(fn, intervalMs = 8000, enabled = true) {
  const fnRef = useRef(fn);
  fnRef.current = fn;

  useEffect(() => {
    if (!enabled) return undefined;
    const tick = () => {
      if (document.visibilityState === 'visible') {
        fnRef.current();
      }
    };
    const timer = setInterval(tick, intervalMs);
    return () => clearInterval(timer);
  }, [intervalMs, enabled]);
}
