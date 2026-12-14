import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { Light as LightValue, Location, Measure, Profile, Provider } from "../../api/types";
import { LIGHTS } from "../../components/format";

/** Ampel mit Text (Farbe nie allein als Informationsträger, WCAG 1.4.1). */
export function Light({ value, short = false }: { value: LightValue | null | undefined; short?: boolean }) {
  if (!value) return <span className="muted">–</span>;
  const info = LIGHTS[value];
  const label = short ? info.label.split(" – ")[0] : info.label;
  return <span className={`light ${value}`}>{label}</span>;
}

export function Badge({ kind, children }: { kind: "ok" | "warn" | "err" | ""; children: React.ReactNode }) {
  return <span className={`badge ${kind}`}>{children}</span>;
}

const STALE = 60_000;
export const useLocations = (enabled = true) =>
  useQuery({
    queryKey: ["catalog", "locations"],
    queryFn: () => api.get<Location[]>("/catalog/locations"),
    staleTime: STALE,
    enabled,
  });
export const useLocationOptions = () =>
  useQuery({
    queryKey: ["location-options"],
    queryFn: () => api.get<{ id: string; name: string }[]>("/lookups/locations"),
    staleTime: STALE,
  });
export const useProviders = (enabled = true) =>
  useQuery({
    queryKey: ["catalog", "providers"],
    queryFn: () => api.get<Provider[]>("/catalog/providers"),
    staleTime: STALE,
    enabled,
  });
export const useMeasures = (enabled = true) =>
  useQuery({
    queryKey: ["catalog", "measures"],
    queryFn: () => api.get<Measure[]>("/catalog/measures"),
    staleTime: STALE,
    enabled,
  });
export const useProfiles = (enabled = true) =>
  useQuery({
    queryKey: ["catalog", "profiles"],
    queryFn: () => api.get<Profile[]>("/catalog/profiles"),
    staleTime: STALE,
    enabled,
  });

/** Leere Eingaben als null senden (Datums- und Auswahlfelder). */
export const orNull = (v: string) => (v.trim() ? v : null);
