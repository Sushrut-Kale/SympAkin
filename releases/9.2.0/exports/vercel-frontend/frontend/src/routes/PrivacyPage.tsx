import React from "react";
import { BookOpen, Database, Lock, ShieldCheck, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useConsultationController } from "@/hooks/useConsultationController";

export const PrivacyPage: React.FC = () => {
  const { sessionId, deleteAndExit, lastError } = useConsultationController();

  return (
    <AppShell>
      <div className="space-y-4">
        <section className="hospital-card p-6 space-y-4" data-testid="privacy-page">
          {lastError && <p role="alert" className="text-sm text-[#912018]">{lastError.title}. {lastError.detail}</p>}
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-[#E1EFF8] p-2.5 text-[#226087]">
              <Lock className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-[#183247]">Local Privacy, Offline Runtime &amp; Asset Attributions</h1>
              <p className="text-xs text-[#516575]">
                How SympAkin keeps clinical text local and satisfies third-party open asset licenses.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
            <div className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4 space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-[#183247]">
                <ShieldCheck className="h-4 w-4 text-[#1E6B52]" />
                <span>Zero External AI APIs &amp; Telemetry</span>
              </div>
              <p className="text-[#183247] leading-relaxed">
                Natural-language understanding, local transformer inference, Bayesian reasoning, and adaptive question
                selection execute offline on loopback (<code>127.0.0.1</code>). No patient text or audio is uploaded externally.
              </p>
            </div>

            <div className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4 space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-[#183247]">
                <Database className="h-4 w-4 text-[#226087]" />
                <span>Browser &amp; SQLite Session Handling</span>
              </div>
              <p className="text-[#183247] leading-relaxed">
                The browser keeps the session token in memory. The local SQLite database stores consultation
                text and confirmed observations. Delete the session here before closing the page if you want
                to remove its records. Expiry prevents further access. Startup removes expired sessions.
              </p>
            </div>
          </div>

          {/* Section 40 Local Third-Party Asset Attribution */}
          <div className="rounded-xl border border-[#DCE8F0] bg-white p-4 space-y-2.5 text-xs" data-testid="asset-attribution-card">
            <div className="flex items-center gap-1.5 font-bold text-[#183247]">
              <BookOpen className="h-4 w-4 text-[#226087]" />
              <span>Third-Party 3D Asset Provenance &amp; Licensing</span>
            </div>
            <ul className="space-y-1.5 text-[#516575]">
              <li>
                <strong className="text-[#183247]">3D Doctor Character &amp; Patient Surface Mesh:</strong> Assembled locally
                from MakeHuman / MPFB2 community CC0 asset packs (<strong>CC0-1.0 Public Domain</strong>).
              </li>
              <li>
                <strong className="text-[#183247]">Internal Skeletal, Muscular &amp; Organ Subsets (102 FMA structures):</strong>{" "}
                Derived from BodyParts3D, © The Database Center for Life Science (DBCLS), distributed via{" "}
                <code>Kevin-Mattheus-Moerman/BodyParts3D</code> under{" "}
                <strong>CC-BY-SA-2.1-JP</strong> (Share-Alike &amp; Attribution preserved). Repository build tooling
                used under <strong>MIT License</strong>.
              </li>
              <li>
                <strong className="text-[#183247]">Bundled Local License Texts:</strong>{" "}
                <code>/assets/anatomy/licenses/CC0_1_0_MAKEHUMAN.txt</code>,{" "}
                <code>/assets/anatomy/licenses/CC_BY_SA_2_1_JP_BODYPARTS3D.txt</code>,{" "}
                <code>/assets/anatomy/licenses/MIT_BODYPARTS3D_REPO_TOOLS.txt</code>.
              </li>
            </ul>
          </div>

          <div className="rounded-xl border border-[#DCE8F0] bg-white p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs text-[#183247]">
              {sessionId
                ? `Active session (${sessionId}) can be purged from local SQLite storage right now.`
                : "No active session is currently held in memory."}
            </div>
            {sessionId && (
              <button
                type="button"
                onClick={deleteAndExit}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#B42318] px-4 py-2 text-xs font-semibold text-white hover:bg-[#912018]"
              >
                <Trash2 className="h-3.5 w-3.5" /> Delete Active Session Now
              </button>
            )}
          </div>
        </section>
      </div>
    </AppShell>
  );
};
