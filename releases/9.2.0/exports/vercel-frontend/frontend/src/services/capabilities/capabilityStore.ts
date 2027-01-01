/**
 * Centralized Runtime Capability Store synced from /api/v1/system/capabilities.
 */
import { create } from "zustand";
import { useConnectionStore } from "@/services/connection/connectionManager";

export type CapabilityStatusValue =
  | "available"
  | "unavailable"
  | "loading"
  | "restricted"
  | "requires_installation"
  | "hardware_unsupported"
  | "license_restricted"
  | "temporarily_failed";

export interface CapabilityEntry {
  status: CapabilityStatusValue;
  available: boolean;
  explanation: string;
  required_pack: string | null;
  engine: string | null;
}

export interface CapabilityRegistryPayload {
  operating_mode: string;
  execution_profile: string;
  hardware: Record<string, unknown> | null;
  capability_count: number;
  available_count: number;
  capabilities: Record<string, CapabilityEntry>;
  clinical_validation: boolean;
  research_notice: string;
}

interface CapabilityStoreState {
  loading: boolean;
  registry: CapabilityRegistryPayload | null;
  error: string | null;
  refresh: () => Promise<void>;
  isAvailable: (key: string) => boolean;
  getEntry: (key: string) => CapabilityEntry | null;
}

export const useCapabilityStore = create<CapabilityStoreState>((set, get) => ({
  loading: false,
  registry: null,
  error: null,
  refresh: async () => {
    const conn = useConnectionStore.getState();
    set({ loading: true, error: null });
    try {
      const resp = await fetch(`${conn.activeApiBaseUrl}/api/v1/system/capabilities`, {
        headers: { ...conn.getAuthHeaders() },
        signal: AbortSignal.timeout(5000),
      });
      if (!resp.ok) {
        set({ loading: false, error: `Capability check failed (${resp.status})` });
        return;
      }
      const data = (await resp.json()) as CapabilityRegistryPayload;
      set({ loading: false, registry: data, error: null });
    } catch (err) {
      set({ loading: false, error: err instanceof Error ? err.message : "Backend unavailable" });
    }
  },
  isAvailable: (key) => Boolean(get().registry?.capabilities?.[key]?.available),
  getEntry: (key) => get().registry?.capabilities?.[key] ?? null,
}));
