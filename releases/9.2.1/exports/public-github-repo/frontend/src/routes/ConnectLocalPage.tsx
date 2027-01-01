import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Cloud, Download, HardDrive, Lock, Plug, RefreshCw, ShieldCheck, Unplug } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useConnectionStore } from "@/services/connection/connectionManager";
import { useCapabilityStore } from "@/services/capabilities/capabilityStore";

export const ConnectLocalPage: React.FC = () => {
  const conn = useConnectionStore();
  const capStore = useCapabilityStore();
  const [portInput, setPortInput] = useState(String(conn.localEnginePort));
  const [codeInput, setCodeInput] = useState("");

  useEffect(() => {
    void capStore.refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [conn.activeApiBaseUrl, conn.companionToken]);

  const handleProbe = async () => {
    const p = Number(portInput);
    if (Number.isInteger(p) && p >= 1024 && p <= 65535) {
      conn.setLocalPort(p);
      await conn.probeLocalEngine(p);
    }
  };

  const handlePairComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    const ok = await conn.completePairing(codeInput);
    if (ok) {
      setCodeInput("");
      await capStore.refresh();
    }
  };

  const caps = capStore.registry?.capabilities ? Object.entries(capStore.registry.capabilities) : [];

  return (
    <AppShell>
      <div className="space-y-4" data-testid="connect-local-page">
        <section className="hospital-card p-6 space-y-5">
          <div className="space-y-1.5">
            <h1 className="text-2xl font-bold text-[#183247]">Operating Mode &amp; Local Engine Connection</h1>
            <p className="max-w-2xl text-sm text-[#516575]">
              Choose between the lightweight synthetic online demonstration or your private local engine on loopback (<code>127.0.0.1</code>). Switching modes never silently uploads a local consultation to the cloud.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-4">
            <button
              type="button"
              onClick={() => void conn.probeCloudWithWake(3)}
              data-testid="mode-try-online-btn"
              className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4 text-left hover:border-[#176188] space-y-1.5"
            >
              <Cloud className="h-5 w-5 text-[#176188]" aria-hidden="true" />
              <div className="text-sm font-bold text-[#183247]">Try Online (Cloud Lite)</div>
              <p className="text-xs text-[#516575]">Synthetic demonstration only. No installation required. Heavy local AI disabled.</p>
            </button>

            <button
              type="button"
              onClick={() => void handleProbe()}
              data-testid="mode-connect-local-btn"
              className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4 text-left hover:border-[#176188] space-y-1.5"
            >
              <Plug className="h-5 w-5 text-[#176188]" aria-hidden="true" />
              <div className="text-sm font-bold text-[#183247]">Connect Local Engine</div>
              <p className="text-xs text-[#516575]">Probe 127.0.0.1 for your running companion and approve pairing securely.</p>
            </button>

            <Link
              to="/downloads"
              className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4 text-left hover:border-[#176188] space-y-1.5 block"
            >
              <Download className="h-5 w-5 text-[#176188]" aria-hidden="true" />
              <div className="text-sm font-bold text-[#183247]">Download Full Experience</div>
              <p className="text-xs text-[#516575]">Get the Windows Core package and review optional local AI model packs.</p>
            </Link>

            <button
              type="button"
              onClick={() => {
                conn.setMode("OFFLINE_LOCAL");
                void capStore.refresh();
              }}
              data-testid="mode-offline-local-btn"
              className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4 text-left hover:border-[#176188] space-y-1.5"
            >
              <HardDrive className="h-5 w-5 text-[#1E6B52]" aria-hidden="true" />
              <div className="text-sm font-bold text-[#183247]">Open Offline Application</div>
              <p className="text-xs text-[#516575]">Same-origin local frontend + loopback backend. Strongest privacy boundary.</p>
            </button>
          </div>

          <div className="rounded-xl border border-[#DCE8F0] bg-white p-4 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="space-y-0.5">
                <div className="font-bold text-[#183247]">
                  Active Mode: <span className="font-mono text-[#176188]">{conn.operatingMode}</span> · State:{" "}
                  <span className="font-mono">{conn.connectionState}</span>
                </div>
                <p className="text-[#516575]">{conn.statusDetail}</p>
              </div>
              {conn.companionToken && (
                <button
                  type="button"
                  onClick={() => void conn.disconnectLocal()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#FECDCA] bg-[#FEF3F2] px-3 py-1.5 font-semibold text-[#912018]"
                >
                  <Unplug className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Disconnect</span>
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-end gap-2 pt-2 border-t border-[#DCE8F0]">
              <label className="space-y-1">
                <span className="block font-semibold text-[#183247]">Loopback Port</span>
                <input
                  type="number"
                  min={1024}
                  max={65535}
                  value={portInput}
                  onChange={(e) => setPortInput(e.target.value)}
                  className="w-28 rounded-lg border border-[#DCE8F0] px-2.5 py-1.5 font-mono text-xs text-[#183247]"
                />
              </label>
              <button
                type="button"
                onClick={() => void handleProbe()}
                className="rounded-lg border border-[#DCE8F0] bg-[#F7FBFF] px-3 py-1.5 font-semibold text-[#183247] hover:bg-[#E1EFF8]"
              >
                Check Local Engine
              </button>
              <button
                type="button"
                onClick={() => void conn.startPairing()}
                className="rounded-lg bg-[#176188] px-3 py-1.5 font-semibold text-white hover:bg-[#145070]"
              >
                Request Pairing Code
              </button>
            </div>

            {conn.challengeId && (
              <form onSubmit={handlePairComplete} className="flex flex-wrap items-end gap-2 rounded-lg bg-[#FEF7E6] p-3 border border-[#F0CE86]">
                <label className="space-y-1">
                  <span className="block font-semibold text-[#6E490D]">8-Character Approval Code (from Companion Console)</span>
                  <input
                    type="text"
                    required
                    maxLength={12}
                    placeholder="ABCD2345"
                    value={codeInput}
                    onChange={(e) => setCodeInput(e.target.value.toUpperCase())}
                    className="w-40 rounded-lg border border-[#DCE8F0] bg-white px-2.5 py-1.5 font-mono text-xs text-[#183247]"
                  />
                </label>
                <button
                  type="submit"
                  className="rounded-lg bg-[#176188] px-3 py-1.5 font-semibold text-white hover:bg-[#145070]"
                >
                  Approve &amp; Connect
                </button>
              </form>
            )}
          </div>

          <div className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4 space-y-2 text-xs text-[#183247]">
            <div className="flex items-center gap-1.5 font-bold">
              <Lock className="h-4 w-4 text-[#176188]" aria-hidden="true" />
              <span>Privacy &amp; Browser Trust Comparison</span>
            </div>
            <p className="text-[#516575]">
              When pairing a hosted HTTPS website with <code>127.0.0.1</code>, browsers may prompt for local-network access (or block mixed content in strict browser modes). Always use the <strong>locally bundled offline frontend</strong> (<code>http://127.0.0.1:8000/</code>) for the strongest privacy boundary and universal browser support.
            </p>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-[#183247] flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-[#176188]" aria-hidden="true" />
                <span>Live Runtime Capability Registry</span>
              </h2>
              <button
                type="button"
                onClick={() => void capStore.refresh()}
                className="inline-flex items-center gap-1 rounded-lg border border-[#DCE8F0] bg-white px-2.5 py-1 text-xs font-semibold text-[#183247] hover:bg-[#E1EFF8]"
              >
                <RefreshCw className="h-3 w-3" aria-hidden="true" />
                <span>Refresh</span>
              </button>
            </div>
            {capStore.error && <p className="text-xs text-[#912018]">{capStore.error}</p>}
            {caps.length > 0 ? (
              <div className="overflow-x-auto rounded-xl border border-[#DCE8F0] bg-white">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#F7FBFF] text-[#183247] border-b border-[#DCE8F0]">
                    <tr>
                      <th className="px-3 py-2 font-semibold">Capability</th>
                      <th className="px-3 py-2 font-semibold">Status</th>
                      <th className="px-3 py-2 font-semibold">Explanation</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#DCE8F0]">
                    {caps.map(([key, entry]) => (
                      <tr key={key}>
                        <td className="px-3 py-2 font-mono text-[11px] text-[#183247]">{key}</td>
                        <td className="px-3 py-2">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              entry.available
                                ? "bg-[#ECFDF3] text-[#1E6B52]"
                                : entry.status === "restricted" || entry.status === "license_restricted"
                                  ? "bg-[#FEF7E6] text-[#8A5E14]"
                                  : "bg-[#F4F7F9] text-[#516575]"
                            }`}
                          >
                            {entry.status}
                          </span>
                        </td>
                        <td className="px-3 py-2 text-[#516575]">{entry.explanation}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-xs text-[#516575]">No active backend responded to <code>/api/v1/system/capabilities</code> yet.</p>
            )}
          </div>
        </section>
      </div>
    </AppShell>
  );
};
