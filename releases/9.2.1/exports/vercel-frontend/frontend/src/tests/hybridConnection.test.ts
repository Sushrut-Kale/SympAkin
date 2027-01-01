import { beforeEach, describe, expect, it, vi } from "vitest";
import { useConnectionStore } from "@/services/connection/connectionManager";
import { useCapabilityStore } from "@/services/capabilities/capabilityStore";

describe("Hybrid Cloud-Edge Connection Manager & Capability Store", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useConnectionStore.setState({
      operatingMode: "OFFLINE_LOCAL",
      connectionState: "OFFLINE_ACTIVE",
      activeApiBaseUrl: "",
      cloudApiBaseUrl: "https://sympakin-demo.onrender.com",
      localEnginePort: 8000,
      companionToken: null,
      challengeId: null,
      engineVersion: null,
      wakingAttempt: 0,
    });
  });

  it("keeps pairing tokens strictly in memory and revokes them on disconnect", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify({ challenge_id: "pair_123" }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ companion_token: "spc_secret_mem", engine_version: "9.2.0" }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ disconnected: true }), { status: 200 }));

    const cid = await useConnectionStore.getState().startPairing();
    expect(cid).toBe("pair_123");
    const paired = await useConnectionStore.getState().completePairing("ABCD2345");
    expect(paired).toBe(true);
    expect(useConnectionStore.getState().getAuthHeaders()).toEqual({ "X-Companion-Token": "spc_secret_mem" });
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);

    await useConnectionStore.getState().disconnectLocal();
    expect(useConnectionStore.getState().companionToken).toBeNull();
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("detects major version mismatch on local engine probe", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ engine_version: "8.0.0", status: "ready" }), { status: 200 }),
    );
    const ok = await useConnectionStore.getState().probeLocalEngine(8000);
    expect(ok).toBe(false);
    expect(useConnectionStore.getState().connectionState).toBe("LOCAL_VERSION_MISMATCH");
  });

  it("does not silently fall back to cloud when local engine disconnects", () => {
    useConnectionStore.setState({
      operatingMode: "LOCAL_CORE",
      activeApiBaseUrl: "http://127.0.0.1:8000",
      connectionState: "LOCAL_CONNECTED",
    });
    useConnectionStore.getState().notifyLocalDisconnected();
    expect(useConnectionStore.getState().connectionState).toBe("LOCAL_DISCONNECTED");
    expect(useConnectionStore.getState().operatingMode).toBe("LOCAL_CORE");
    expect(useConnectionStore.getState().activeApiBaseUrl).toBe("http://127.0.0.1:8000");
  });

  it("handles bounded Cloud Lite wake-up retries cleanly", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockRejectedValueOnce(new Error("sleeping"))
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: "ready" }), { status: 200 }));
    const ok = await useConnectionStore.getState().probeCloudWithWake(2);
    expect(ok).toBe(true);
    expect(useConnectionStore.getState().operatingMode).toBe("CLOUD_LITE");
    expect(useConnectionStore.getState().connectionState).toBe("CLOUD_AVAILABLE");
  });

  it("syncs capability availability from active backend", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          operating_mode: "CLOUD_LITE",
          execution_profile: "CLOUD_LITE",
          hardware: null,
          capability_count: 2,
          available_count: 1,
          capabilities: {
            core_reasoning: { status: "available", available: true, explanation: "ok", required_pack: null, engine: "demo" },
            english_asr: { status: "unavailable", available: false, explanation: "cloud lite", required_pack: "sympakin-asr-en", engine: null },
          },
          clinical_validation: false,
          research_notice: "research only",
        }),
        { status: 200 },
      ),
    );
    await useCapabilityStore.getState().refresh();
    expect(useCapabilityStore.getState().isAvailable("core_reasoning")).toBe(true);
    expect(useCapabilityStore.getState().isAvailable("english_asr")).toBe(false);
  });
});
