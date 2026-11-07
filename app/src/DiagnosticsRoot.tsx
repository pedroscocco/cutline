import { Component, useEffect, type ErrorInfo, type ReactNode } from 'react';
import { AppState } from 'react-native';

import { flushDiagnostics, recordDiagnostic, setDiagnosticServer } from './diagnostics';
import { DEFAULT_SERVER } from './settings';

class RenderErrors extends Component<{ children: ReactNode }> {
  componentDidCatch(_error: Error, _info: ErrorInfo) {
    const components = [...(_info.componentStack ?? '').matchAll(/at ([A-Za-z0-9_.$<>-]+)/g)]
      .slice(0, 20).map((m) => m[1].slice(0, 100));
    recordDiagnostic({ kind: 'render_error', outcome: 'error', components });
    // Preserve the normal Expo/RN error handling and RedBox, including the local stack.
    throw _error;
  }
  render() { return this.props.children; }
}

export function DiagnosticsRoot({ children }: { children: ReactNode }) {
  useEffect(() => {
    setDiagnosticServer(DEFAULT_SERVER);
    void flushDiagnostics();
    let previous = performance.now();
    let wasActive = AppState.currentState === 'active';
    const lag = setInterval(() => {
      const now = performance.now();
      const active = AppState.currentState === 'active';
      const delay = now - previous - 1000;
      // Ignore suspend/resume and long OS pauses. This is JS timer delay, not UI FPS.
      if (active && wasActive && delay > 250 && delay < 10000) {
        recordDiagnostic({ kind: 'js_stall', duration_ms: delay, outcome: 'ok' });
      }
      previous = now; wasActive = active;
    }, 1000);
    const sub = AppState.addEventListener('change', () => { previous = performance.now(); wasActive = false; });
    const flush = setInterval(() => { void flushDiagnostics(); }, 15000);
    return () => { clearInterval(lag); clearInterval(flush); sub.remove(); };
  }, []);
  return <RenderErrors>{children}</RenderErrors>;
}
