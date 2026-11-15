import AsyncStorage from '@react-native-async-storage/async-storage';
import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister';
import { focusManager, keepPreviousData, QueryClient, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import { AppState } from 'react-native';

import { api, type Place, type PlanRequest, type PlanResponse } from './api';
import { ymd } from './theme';

const DAY = 24 * 60 * 60 * 1000;

export const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 2, retryDelay: (n) => Math.min(500 * 2 ** n, 3000) } },
});

// Only queries marked `meta.persist` reach the disk. Live status and plans never do:
// a stale disruption or a departed train must not reappear on a cold start.
export const persistOptions = {
  persister: createAsyncStoragePersister({ storage: AsyncStorage, key: 'cutline.cache.v1', throttleTime: 1000 }),
  maxAge: 7 * DAY,
  buster: '1',
  dehydrateOptions: { shouldDehydrateQuery: (q: { state: { status: string }; meta?: Record<string, unknown> }) => q.state.status === 'success' && q.meta?.persist === true },
};

focusManager.setEventListener((handle) => {
  const sub = AppState.addEventListener('change', (s) => handle(s === 'active'));
  return () => sub.remove();
});

/**
 * A day's no-bikes windows. Keyed by date because they are a fact about that date.
 * The server's `status` field is only true at the moment of the call, so screens must
 * derive the status from these windows and the current time (see `bikesAt`).
 */
export function useBikeWindows(base: string, day: Date) {
  const date = ymd(day);
  return useQuery({
    queryKey: ['windows', base, date],
    queryFn: () => api.bikeWindows(base, date),
    staleTime: 5 * 60 * 1000,
    gcTime: 7 * DAY,
    meta: { persist: true },
  });
}

export function useWhatsNew(base: string) {
  return useQuery({
    queryKey: ['whats-new', base],
    queryFn: () => api.whatsNew(base),
    staleTime: 10 * 60 * 1000,
  });
}

export function useLineStatus(base: string, lines: string[]) {
  return useQuery({
    queryKey: ['line-status', base, lines],
    queryFn: () => api.lineStatus(base, lines),
    staleTime: 60 * 1000,
    refetchInterval: 2 * 60 * 1000,
  });
}

/** Place suggestions. The old list stays up while typing, so results don't blink. */
export function usePlaces(base: string, text: string, session: string) {
  return useQuery({
    queryKey: ['places', base, text],
    queryFn: () => api.places(base, text, session),
    enabled: text.length >= 2,
    placeholderData: keepPreviousData,
    gcTime: 30 * 1000, // short on purpose: Google results are not for keeping
    retry: 1,
  });
}

const spot = (p: Place) => `${p.lat.toFixed(4)},${p.lon.toFixed(4)}`;
const tripOf = (r: PlanRequest) => [spot(r.from), spot(r.to), r.depart_at, r.max_cycle_min, r.pace, r.bike].join('|');

/**
 * A plan that fills in as trains answer. Re-ranking the same trip keeps the last
 * finished plan on screen until the new one is done, so rows never collapse and refill.
 */
export function usePlan(base: string, req: PlanRequest | null) {
  const client = useQueryClient();
  const trip = req ? tripOf(req) : 'none';
  const start = useQuery({
    queryKey: ['plan', base, trip, req?.preference],
    queryFn: () => api.planStart(base, req!),
    enabled: !!req,
    staleTime: 60 * 1000,
    gcTime: 5 * 60 * 1000,
    refetchOnWindowFocus: false,
    retry: 1,
  });
  const jobId = start.data?.progress?.job_id;
  const job = useQuery({
    queryKey: ['plan-job', base, jobId],
    queryFn: () => api.planJob(base, jobId!),
    enabled: !!jobId && !start.data?.progress?.done,
    refetchInterval: (q) => (q.state.status === 'error' || q.state.data?.progress?.done ? false : 500),
    staleTime: (q) => (q.state.data?.progress?.done ? Infinity : 0),
    gcTime: 5 * 60 * 1000,
    refetchOnWindowFocus: false,
    retry: 3,
  });
  const live: PlanResponse | null = job.data ?? start.data ?? null;
  const done = !!live?.progress?.done;
  const settledKey = ['plan-settled', base, trip];

  useEffect(() => {
    if (live && done) client.setQueryData(settledKey, live);
  }, [live, done]); // eslint-disable-line react-hooks/exhaustive-deps

  const settled = useQuery<PlanResponse | null>({ queryKey: settledKey, enabled: false, gcTime: 5 * 60 * 1000 });
  const plan = !done && settled.data ? { ...settled.data, progress: live?.progress } : live;
  const failed = job.isError ? 'Lost touch with the server while checking trains. Pull down to retry.' : null;

  return {
    plan,
    loading: !!req && (start.isPending || (!!live && !done && !failed)),
    error: failed ?? (start.error ? start.error.message : null),
    refresh: start.refetch,
  };
}
