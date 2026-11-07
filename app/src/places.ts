import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, type Place } from './api';
import type { IconName } from './components/ui';

// Mirrors `Icon` in engine/cutline/saved.py.
export const PLACE_ICONS = [
  'home', 'work', 'school', 'fitness-center', 'park', 'local-cafe', 'restaurant', 'shopping-cart',
  'favorite', 'star', 'pedal-bike', 'sports-soccer', 'local-hospital', 'local-library', 'train', 'flag',
] as const satisfies readonly IconName[];
export type PlaceIcon = (typeof PLACE_ICONS)[number];

export interface SavedPlace {
  id: string; name: string; icon: PlaceIcon; lat: number; lon: number; label: string; sub?: string | null;
}

/** What a journey needs: the rider's name for it, with the real place underneath. */
export const asPlace = (p: SavedPlace): Place => ({ label: p.name, sub: p.label, lat: p.lat, lon: p.lon });

export function useSavedPlaces(base: string) {
  return useQuery({
    queryKey: ['saved', base],
    queryFn: () => api.op<{ places: SavedPlace[] }>(base, 'list_saved_places', {}).then((r) => r.places),
    staleTime: 30 * 1000,
    gcTime: 7 * 24 * 60 * 60 * 1000,
    meta: { persist: true },
  });
}

export type Draft = { id?: string; name: string; icon: PlaceIcon; place: Place | null };

export function usePlaceEdits(base: string) {
  const client = useQueryClient();
  const key = ['saved', base];
  const save = useMutation({
    mutationFn: (d: Draft) => api.op<SavedPlace>(base, 'save_place', {
      ...(d.id ? { place_id: d.id } : {}), name: d.name.trim(), icon: d.icon,
      lat: d.place!.lat, lon: d.place!.lon, label: d.place!.label, sub: d.place!.sub ?? null,
    }),
    onSuccess: (p) => client.setQueryData<SavedPlace[]>(key, (old = []) =>
      old.some((x) => x.id === p.id) ? old.map((x) => (x.id === p.id ? p : x)) : [...old, p]),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.op(base, 'remove_saved_place', { place_id: id }),
    onSuccess: (_, id) => client.setQueryData<SavedPlace[]>(key, (old = []) => old.filter((x) => x.id !== id)),
  });
  return { save, remove };
}
