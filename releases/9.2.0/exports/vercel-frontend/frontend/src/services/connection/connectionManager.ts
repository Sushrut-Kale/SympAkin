/**
 * Centralized Hybrid Cloud-Edge Connection Manager (SympAkin 9.2.0).
 * - Holds pairing tokens strictly in memory (never localStorage/sessionStorage).
 * - Never silently falls back to cloud during an active local consultation.
 * - Uses bounded exponential backoff for Render cold-start waking (zero keep-alive abuse).
 */
import { create } from "zustand";

export type OperatingMode = "CLOUD_LITE" | "LOCAL_CORE" | "LOCAL_FULL" | "OFFLINE_LOCAL";

export type ConnectionState =
  | "INITIALIZING"
  | "CLOUD_AVAILABLE"
  | "CLOUD_WAKING"
  | "CLOUD_UNAVAILABLE"
  | "LOCAL_NOT_INSTALLED"
  | "LOCAL_NOT_RUNNING"
  | "LOCAL_DISCOVERED"
  | "LOCAL_PAIRING_REQUIRED"
  | "LOCAL_PAIRING"
  | "LOCAL_CONNECTED"
  | "LOCAL_VERSION_MISMATCH"
  | "LOCAL_CAPABILITY_LIMITED"
  | "LOCAL_DISCONNECTED"
  | "OFFLINE_READY"
  | "OFFLINE_ACTIVE"
  | "ERROR";

export const APP_CLIENT_VERSION = "9.2.0";

const metaEnv = (import.meta as unknown as { env?: Record<string, string | undefined> }).env ?? {};
const envCloudUrl = (metaEnv.VITE_CLOUD_API_BASE_URL || "").replace(/\/+$/, "");
const envLocalPort = Number(metaEnv.VITE_LOCAL_ENGINE_PORT || "8000");

export function isLoopbackOrigin(): boolean {
  if (typeof window === "undefined") return true;
  const h = window.location.hostname;
  return h === "127.0.0.1" || h === "localhost" || h === "[::1]";
}

export interface ConnectionStoreState {
  operatingMode: OperatingMode;
  connectionState: ConnectionState;
  activeApiBaseUrl: string;
  cloudApiBaseUrl: string;
  localEnginePort: number;
  companionToken: string | null; // Memory-only credential
  engineVersion: string | null;
  challengeId: string | null;
  statusDetail: string;
  wakingAttempt: number;

  setMode: (mode: OperatingMode, apiBaseUrl?: string) => void;
  setLocalPort: (port: number) => void;
  probeLocalEngine: (port?: number) => Promise<boolean>;
  probeCloudWithWake: (maxAttempts?: number) => Promise<boolean>;
  startPairing: () => Promise<string | null>;
  completePairing: (pairingCode: string) => Promise<boolean>;
  disconnectLocal: () => Promise<void>;
  notifyLocalDisconnected: () => void;
  getAuthHeaders: () => Record<string, string>;
}

const initialMode: OperatingMode = isLoopbackOrigin() || !envCloudUrl ? "OFFLINE_LOCAL" : "CLOUD_LITE";
const initialState: ConnectionState = isLoopbackOrigin() || !envCloudUrl ? "OFFLINE_ACTIVE" : "INITIALIZING";
const initialBase = isLoopbackOrigin() ? "" : envCloudUrl;

export const useConnectionStore = create<ConnectionStoreState>((set, get) => ({
  operatingMode: initialMode,
  connectionState: initialState,
  activeApiBaseUrl: initialBase,
  cloudApiBaseUrl: envCloudUrl,
  localEnginePort: Number.isFinite(envLocalPort) && envLocalPort > 0 ? envLocalPort : 8000,
  companionToken: null,
  engineVersion: null,
  challengeId: null,
  statusDetail: isLoopbackOrigin() ? "Running locally on loopback (offline-capable)." : envCloudUrl ? "Connecting to Cloud Lite…" : "Same-origin backend active.",
  wakingAttempt: 0,

  setMode: (mode, apiBaseUrl) => {
    const { cloudApiBaseUrl, localEnginePort, companionToken } = get();
    // Never retain pairing token when leaving local mode
    if (mode === "CLOUD_LITE") {
      set({
        operatingMode: mode,
        activeApiBaseUrl: apiBaseUrl ?? cloudApiBaseUrl,
        connectionState: cloudApiBaseUrl ? "CLOUD_AVAILABLE" : "CLOUD_UNAVAILABLE",
        companionToken: null,
        challengeId: null,
        statusDetail: cloudApiBaseUrl ? "Synthetic Cloud Lite demonstration active." : "Cloud Lite URL is not configured.",
      });
    } else if (mode === "OFFLINE_LOCAL") {
      set({
        operatingMode: mode,
        activeApiBaseUrl: "",
        connectionState: "OFFLINE_ACTIVE",
        statusDetail: "Using bundled local frontend and loopback backend (offline-capable).",
      });
    } else {
      set({
        operatingMode: mode,
        activeApiBaseUrl: apiBaseUrl ?? (isLoopbackOrigin() ? "" : `http://127.0.0.1:${localEnginePort}`),
        connectionState: companionToken || isLoopbackOrigin() ? "LOCAL_CONNECTED" : "LOCAL_PAIRING_REQUIRED",
        statusDetail: companionToken || isLoopbackOrigin() ? "Connected to local engine." : "Approve pairing code to connect.",
      });
    }
  },

  setLocalPort: (port) => {
    if (Number.isInteger(port) && port >= 1024 && port <= 65535) {
      set({ localEnginePort: port });
    }
  },

  probeLocalEngine: async (portArg) => {
    const port = portArg ?? get().localEnginePort;
    const base = `http://127.0.0.1:${port}`;
    try {
      const resp = await fetch(`${base}/api/v1/companion/health`, { method: "GET", signal: AbortSignal.timeout(2500) });
      if (!resp.ok) {
        set({ connectionState: "LOCAL_NOT_RUNNING", statusDetail: "Local engine not detected on loopback." });
        return false;
      }
      const data = (await resp.json()) as { engine_version?: string; status?: string };
      const ver = data.engine_version ?? null;
      if (ver && ver.split(".")[0] !== APP_CLIENT_VERSION.split(".")[0]) {
        set({
          connectionState: "LOCAL_VERSION_MISMATCH",
          engineVersion: ver,
          statusDetail: `Version mismatch: engine ${ver} vs website ${APP_CLIENT_VERSION}.`,
        });
        return false;
      }
      set({
        connectionState: isLoopbackOrigin() ? "OFFLINE_READY" : "LOCAL_DISCOVERED",
        engineVersion: ver,
        localEnginePort: port,
        statusDetail: isLoopbackOrigin()
          ? `Local engine ${ver ?? ""} ready on 127.0.0.1:${port}.`
          : `Local engine ${ver ?? ""} detected — explicit pairing approval required.`,
      });
      return true;
    } catch {
      set({
        connectionState: "LOCAL_NOT_RUNNING",
        statusDetail: "Local engine not detected. Start SympAkin Companion or open the offline local app.",
      });
      return false;
    }
  },

  probeCloudWithWake: async (maxAttempts = 4) => {
    const base = get().cloudApiBaseUrl;
    if (!base) {
      set({ connectionState: "CLOUD_UNAVAILABLE", statusDetail: "No Cloud Lite backend URL configured." });
      return false;
    }
    for (let attempt = 1; attempt <= maxAttempts; attempt++) {
      set({ connectionState: "CLOUD_WAKING", wakingAttempt: attempt, statusDetail: `Waking Cloud Lite service (attempt ${attempt}/${maxAttempts})…` });
      try {
        const resp = await fetch(`${base}/health/ready`, { method: "GET", signal: AbortSignal.timeout(8000) });
        if (resp.ok) {
          set({
            operatingMode: "CLOUD_LITE",
            activeApiBaseUrl: base,
            connectionState: "CLOUD_AVAILABLE",
            wakingAttempt: 0,
            statusDetail: "Cloud Lite synthetic demonstration ready.",
          });
          return true;
        }
      } catch {
        // Bounded exponential backoff (no infinite polling)
      }
      if (attempt < maxAttempts) {
        await new Promise((r) => setTimeout(r, Math.min(8000, 1000 * 2 ** (attempt - 1))));
      }
    }
    set({
      connectionState: "CLOUD_UNAVAILABLE",
      wakingAttempt: 0,
      statusDetail: "Cloud Lite did not respond in time (free-tier instances may sleep after 15 min). Retry or launch the Local Engine.",
    });
    return false;
  },

  startPairing: async () => {
    const port = get().localEnginePort;
    const base = `http://127.0.0.1:${port}`;
    set({ connectionState: "LOCAL_PAIRING", statusDetail: "Requesting pairing challenge from Local Companion…" });
    try {
      const resp = await fetch(`${base}/api/v1/companion/pairing/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client_version: APP_CLIENT_VERSION }),
        signal: AbortSignal.timeout(5000),
      });
      if (!resp.ok) {
        const err = (await resp.json().catch(() => ({}))) as { detail?: { message?: string } };
        set({ connectionState: "ERROR", statusDetail: err.detail?.message ?? `Pairing rejected (${resp.status}).` });
        return null;
      }
      const data = (await resp.json()) as { challenge_id: string };
      set({
        challengeId: data.challenge_id,
        connectionState: "LOCAL_PAIRING_REQUIRED",
        statusDetail: "Enter the 8-character approval code shown in your Local Companion console.",
      });
      return data.challenge_id;
    } catch {
      set({ connectionState: "LOCAL_NOT_RUNNING", statusDetail: "Could not reach Local Companion for pairing." });
      return null;
    }
  },

  completePairing: async (pairingCode) => {
    const { localEnginePort, challengeId } = get();
    if (!challengeId) return false;
    const base = `http://127.0.0.1:${localEnginePort}`;
    try {
      const resp = await fetch(`${base}/api/v1/companion/pairing/complete`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          challenge_id: challengeId,
          pairing_code: pairingCode.trim().toUpperCase(),
          client_version: APP_CLIENT_VERSION,
        }),
        signal: AbortSignal.timeout(5000),
      });
      if (!resp.ok) {
        const err = (await resp.json().catch(() => ({}))) as { detail?: { message?: string } };
        set({ connectionState: "LOCAL_PAIRING_REQUIRED", statusDetail: err.detail?.message ?? "Invalid pairing code." });
        return false;
      }
      const data = (await resp.json()) as { companion_token: string; engine_version?: string };
      set({
        operatingMode: "LOCAL_CORE",
        activeApiBaseUrl: base,
        companionToken: data.companion_token,
        challengeId: null,
        engineVersion: data.engine_version ?? null,
        connectionState: "LOCAL_CONNECTED",
        statusDetail: "Paired securely with Local Engine (token held in memory only).",
      });
      return true;
    } catch {
      set({ connectionState: "ERROR", statusDetail: "Failed to complete pairing with Local Companion." });
      return false;
    }
  },

  disconnectLocal: async () => {
    const { localEnginePort, companionToken, cloudApiBaseUrl } = get();
    if (companionToken) {
      await fetch(`http://127.0.0.1:${localEnginePort}/api/v1/companion/disconnect`, {
        method: "POST",
        headers: { "X-Companion-Token": companionToken },
        signal: AbortSignal.timeout(3000),
      }).catch(() => undefined);
    }
    set({
      companionToken: null,
      challengeId: null,
      connectionState: isLoopbackOrigin() ? "OFFLINE_ACTIVE" : "LOCAL_DISCONNECTED",
      operatingMode: isLoopbackOrigin() ? "OFFLINE_LOCAL" : cloudApiBaseUrl ? "CLOUD_LITE" : "LOCAL_CORE",
      activeApiBaseUrl: isLoopbackOrigin() ? "" : cloudApiBaseUrl,
      statusDetail: "Disconnected from Local Engine and revoked pairing token.",
    });
  },

  notifyLocalDisconnected: () => {
    // Pause consultation — NEVER silently fall back to Cloud Lite!
    set({
      connectionState: "LOCAL_DISCONNECTED",
      statusDetail: "Local Engine disconnected. Consultation paused — reconnect locally or start a new Cloud Lite demo.",
    });
  },

  getAuthHeaders: (): Record<string, string> => {
    const tok = get().companionToken;
    if (!tok) return {};
    return { "X-Companion-Token": tok };
  },
}));
