import { Component, useEffect, type ErrorInfo, type ReactNode } from 'react';
import { AppState, Pressable, StyleSheet, Text, View } from 'react-native';

import { flushDiagnostics, recordDiagnostic, setDiagnosticServer } from './diagnostics';
import { DEFAULT_SERVER } from './settings';

class RenderErrors extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(_error: Error, _info: ErrorInfo) {
    const components = [...(_info.componentStack ?? '').matchAll(/at ([A-Za-z0-9_.$<>-]+)/g)]
      .slice(0, 20).map((m) => m[1].slice(0, 100));
    recordDiagnostic({ kind: 'render_error', outcome: 'error', components });
    void flushDiagnostics();
    // Keep Expo's RedBox and local stack in development. A production bundle has no
    // red screen, so it would otherwise leave the rider on a blank page.
    if (__DEV__) throw _error;
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <View style={st.crash}>
        <Text style={st.crashTitle}>Something went wrong</Text>
        <Text style={st.crashBody}>It has been logged. Reloading usually gets you back.</Text>
        <Pressable onPress={() => this.setState({ failed: false })} accessibilityRole="button" style={st.crashButton}>
          <Text style={st.crashAction}>Reload</Text>
        </Pressable>
      </View>
    );
  }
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

// Plain styles on purpose: this must render even if the theme or fonts are what failed.
const st = StyleSheet.create({
  crash: { flex: 1, justifyContent: 'center', padding: 24, backgroundColor: '#ECEFF2' },
  crashTitle: { fontSize: 24, fontWeight: '700', color: '#101216' },
  crashBody: { fontSize: 16, lineHeight: 22, marginTop: 8, color: '#3A3F47' },
  crashButton: { height: 58, borderRadius: 29, marginTop: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: '#3F1AC4' },
  crashAction: { fontSize: 16, fontWeight: '700', color: '#FFFFFF' },
});
