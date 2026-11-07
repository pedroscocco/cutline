import { Accelerometer } from 'expo-sensors';
import { useEffect, useRef } from 'react';

const JOLT_G = 2.2; // a firm shake; walking and riding stay well under this
const JOLTS = 3;
const WITHIN_MS = 900;
const COOLDOWN_MS = 3000;

/** Calls `onShake` after three firm jolts in quick succession. */
export function useShake(onShake: () => void, enabled: boolean) {
  const latest = useRef(onShake);
  useEffect(() => { latest.current = onShake; });
  useEffect(() => {
    if (!enabled) return;
    Accelerometer.setUpdateInterval(80);
    let jolts: number[] = [];
    let last = 0;
    const sub = Accelerometer.addListener(({ x, y, z }) => {
      if (Math.sqrt(x * x + y * y + z * z) < JOLT_G) return;
      const now = Date.now();
      jolts = [...jolts.filter((t) => now - t < WITHIN_MS), now];
      if (jolts.length >= JOLTS && now - last > COOLDOWN_MS) {
        last = now;
        jolts = [];
        latest.current();
      }
    });
    return () => sub.remove();
  }, [enabled]);
}
