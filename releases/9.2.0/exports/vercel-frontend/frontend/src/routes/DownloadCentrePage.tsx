import React from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Download, HardDrive, Info, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/AppShell";

interface PackItem {
  id: string;
  title: string;
  size: string;
  required: boolean;
  features: string;
  hardware: string;
  license: string;
  status: string;
  prerequisites: string;
  sha256?: string;
}

const PACKS: PackItem[] = [
  {
    id: "sympakin-core",
    title: "Windows Core Application + Local Companion",
    size: "23.21 MB (9.1.1rc1 verified ZIP; 9.2.0 candidate built locally)",
    required: true,
    features: "Bayesian reasoning (49 synthetic pathologies), adaptive EIG questioning, curated NLP, 3D doctor, interactive anatomy, offline SQLite sessions, loopback pairing.",
    hardware: "4 GB RAM minimum, dual-core CPU, WebGL or 2D fallback",
    license: "MIT (source); CC0-1.0 / CC-BY-SA-2.1-JP (3D assets)",
    status: "Eligible for GitHub Releases (< 2 GiB asset limit)",
    prerequisites: "Requires Python 3.13 + pinned lockfile install (not a self-contained EXE installer).",
    sha256: "7917a64e7749005ffda05a299e9b872ac9e53222141508d63d805aea54c867ce (9.1.1rc1 baseline)",
  },
  {
    id: "sympakin-asr-en",
    title: "English Offline Speech Recognition (Whisper Large V3 Turbo)",
    size: "1.51 GiB (1,622,448,956 bytes)",
    required: false,
    features: "Offline English transcription with editable Stage-A review before submission.",
    hardware: "8 GB RAM (16 GB + 6+ GB VRAM recommended for CUDA; CPU fallback supported)",
    license: "MIT (openai/whisper-large-v3-turbo)",
    status: "Eligible GitHub Release asset (excluded from Git history)",
    prerequisites: "Isolated .venv_voice environment. Hindi & Marathi ASR remain restricted.",
    sha256: "86c1a8469800bcfc1ef1c7b6ccb83dad5d179ff11380c07a87218c354215e05a",
  },
  {
    id: "sympakin-tts-pack",
    title: "Offline Doctor Voice Pack (Kokoro EN/HI + Bol Marathi Q8)",
    size: "~460 MB",
    required: false,
    features: "Local offline doctor speech synthesis with model-derived viseme lip sync.",
    hardware: "8 GB RAM, ONNX Runtime (CPU/GPU)",
    license: "Apache-2.0 weights; optional runtime deps include GPLv3+ (phonemizer, piper-tts)",
    status: "Upstream acquisition recommended pending GPL bundle review",
    prerequisites: "Isolated .venv_voice environment.",
  },
  {
    id: "sympakin-nlp-advanced",
    title: "Advanced Medical NLP Pack (BiomedBERT Hybrid Worker)",
    size: "~450 MB",
    required: false,
    features: "Neural span extraction paired with deterministic safety & confirmation staging.",
    hardware: "8 GB RAM (GPU accelerates inference)",
    license: "Apache-2.0 / MIT (verify individual checkpoints)",
    status: "Local research checkout / review required before public upload",
    prerequisites: "Isolated .venv_nlp environment.",
  },
  {
    id: "sympakin-multilingual",
    title: "Multilingual Translation Pack (IndicTrans2 Distilled 200M)",
    size: "~1.58 GiB",
    required: false,
    features: "Offline English/Hindi/Marathi translation support for typed text.",
    hardware: "8 GB RAM, 4+ GB VRAM recommended",
    license: "MIT (AI4Bharat IndicTrans2)",
    status: "Acquire from official Hugging Face upstream",
    prerequisites: "Isolated .venv_mt environment. HI/MR ASR remains restricted.",
  },
  {
    id: "sympakin-research-extensions",
    title: "Research Knowledge Graph & Dataset Archive",
    size: "69+ GB (local research only)",
    required: false,
    features: "Association-based reasoning tables (separate score semantics from Bayesian probabilities).",
    hardware: "16 GB RAM, 80+ GB free storage",
    license: "Mixed (incl. SIDER CC-BY-NC-SA-4.0; HealthSearchQA / MedDialog unknown)",
    status: "Not eligible for public redistribution",
    prerequisites: "Full local research workspace; obtain source datasets from original providers.",
  },
];

export const DownloadCentrePage: React.FC = () => {
  return (
    <AppShell>
      <div className="space-y-4" data-testid="download-centre-page">
        <section className="hospital-card p-6 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1.5">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-[#E1EFF8] px-3 py-1 text-xs font-semibold text-[#176188]">
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Modular Local Distribution</span>
              </div>
              <h1 className="text-2xl font-bold text-[#183247]">Download Centre</h1>
              <p className="max-w-2xl text-sm text-[#516575]">
                Run SympAkin entirely on your Windows laptop for maximum privacy and optional offline AI capabilities. Install only the packs your hardware supports.
              </p>
            </div>
            <Link
              to="/connect"
              className="inline-flex items-center gap-2 rounded-xl bg-[#176188] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#145070]"
            >
              <HardDrive className="h-4 w-4" aria-hidden="true" />
              <span>Connect Local Engine</span>
            </Link>
          </div>

          <div className="rounded-xl border border-[#F0CE86] bg-[#FEF7E6] p-3.5 text-xs text-[#6E490D] flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-semibold">Honest Prerequisite Notice — No Signed EXE Installer Yet</p>
              <p>
                The Windows Core package is a verified portable ZIP requiring <strong>Python 3.13</strong> and a one-time dependency install (<code>pip install -r requirements_v3_1.lock.txt</code>). A signed Windows EXE installer remains unavailable due to missing installer tooling and WDAC restrictions.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {PACKS.map((p) => (
              <article key={p.id} className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4 space-y-2 text-xs">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <span className="font-mono text-[11px] font-semibold text-[#176188]">{p.id}</span>
                    <h2 className="text-sm font-bold text-[#183247]">{p.title}</h2>
                  </div>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                      p.required
                        ? "border-[#176188] bg-[#E1EFF8] text-[#176188]"
                        : "border-[#DCE8F0] bg-white text-[#516575]"
                    }`}
                  >
                    {p.required ? "Required" : "Optional"}
                  </span>
                </div>
                <p className="text-[#183247]">{p.features}</p>
                <dl className="grid grid-cols-1 gap-1 text-[#516575]">
                  <div><dt className="inline font-semibold text-[#183247]">Size: </dt><dd className="inline">{p.size}</dd></div>
                  <div><dt className="inline font-semibold text-[#183247]">Hardware: </dt><dd className="inline">{p.hardware}</dd></div>
                  <div><dt className="inline font-semibold text-[#183247]">Prerequisites: </dt><dd className="inline">{p.prerequisites}</dd></div>
                  <div><dt className="inline font-semibold text-[#183247]">License: </dt><dd className="inline">{p.license}</dd></div>
                  <div><dt className="inline font-semibold text-[#183247]">Distribution: </dt><dd className="inline">{p.status}</dd></div>
                  {p.sha256 && (
                    <div className="break-all"><dt className="inline font-semibold text-[#183247]">SHA-256: </dt><dd className="inline font-mono text-[10px]">{p.sha256}</dd></div>
                  )}
                </dl>
              </article>
            ))}
          </div>

          <div className="rounded-xl border border-[#DCE8F0] bg-white p-4 space-y-2 text-xs text-[#183247]">
            <div className="flex items-center gap-1.5 font-bold">
              <CheckCircle2 className="h-4 w-4 text-[#1E6B52]" aria-hidden="true" />
              <span>Quick Windows Setup (PowerShell)</span>
            </div>
            <pre className="overflow-x-auto rounded-lg bg-[#183247] p-3 text-[11px] text-[#E1EFF8]">
{`py -3.13 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements_v3_1.lock.txt
.\\.venv\\Scripts\\python.exe -m companion.launcher check
.\\Start-SympAkin.bat`}
            </pre>
            <p className="flex items-start gap-1.5 text-[#516575]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#176188]" aria-hidden="true" />
              <span>Verify downloaded archives against published <code>SHA256SUMS.txt</code> before extracting. Remember that SHA-256 confirms integrity against a known manifest, not publisher identity without signing.</span>
            </p>
          </div>
        </section>
      </div>
    </AppShell>
  );
};
