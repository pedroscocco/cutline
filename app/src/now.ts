import { useEffect, useState } from 'react';
import { AppState } from 'react-native';

/** The current time, refreshed every 30 s and on return to the app, so "now" never goes stale on screen. */
export function useNow() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const beat = () => setNow(new Date());
    const timer = setInterval(beat, 30000);
    const sub = AppState.addEventListener('change', (s) => { if (s === 'active') beat(); });
    return () => { clearInterval(timer); sub.remove(); };
  }, []);
  return now;
}
