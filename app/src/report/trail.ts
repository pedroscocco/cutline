// A rolling log of what just happened, attached to reports. Screens, taps, requests
// and errors; never what was typed.
export type Step = { at: string; kind: string; detail?: string; request_id?: string };

const MAX = 120;
let steps: Step[] = [];

export function trail(kind: string, detail?: string, request_id?: string) {
  steps.push({ at: new Date().toISOString(), kind, detail: detail?.slice(0, 200), request_id });
  if (steps.length > MAX) steps = steps.slice(-MAX);
}

export const trailSnapshot = () => [...steps];
