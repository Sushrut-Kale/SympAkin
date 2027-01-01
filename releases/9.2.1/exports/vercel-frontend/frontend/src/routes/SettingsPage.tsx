import React from "react";
import { Monitor, Sliders, Volume2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { GraphicsQualityMode, usePreferencesStore } from "@/stores/preferencesStore";
import { useVoiceStore } from "@/stores/voiceStore";

const QUALITY_OPTIONS: Array<{ mode: GraphicsQualityMode; label: string; desc: string }> = [
  { mode: "AUTO", label: "Auto (Adaptive)", desc: "Targets smooth desktop frame rate with hysteresis fallback." },
  { mode: "HIGH", label: "High Quality", desc: "Full doctor primary mesh, soft shadows, DPR up to 2x." },
  { mode: "BALANCED", label: "Balanced", desc: "LOD1 character mesh, 512px shadow map, DPR up to 1.5x." },
  { mode: "LOW", label: "Low Power", desc: "LOD2 mesh, shadows disabled, reduced animation cadence." },
  { mode: "2D_FALLBACK", label: "2D Accessible View", desc: "Disables 3D WebGL entirely; preserves full clinical workflow." },
];

export const SettingsPage: React.FC = () => {
  const {
    qualityMode,
    resolvedQualityTier,
    reducedMotion,
    textScale,
    highContrast,
    setQualityMode,
    setReducedMotion,
    setTextScale,
    setHighContrast,
  } = usePreferencesStore();
  const { selectedVoice, speechRate, autoSpeakResponses, experimentalIndicVoice, setPreferences } = useVoiceStore();

  return (
    <AppShell>
      <div className="space-y-4">
        <section className="hospital-card p-6 space-y-5" data-testid="settings-page">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-[#E8F4FC] p-2.5 text-[#2384B8]">
              <Sliders className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-[#173C55]">Consultation &amp; Graphics Preferences</h1>
              <p className="text-xs text-[#4D6879]">
                Configure 3D quality tier, motion comfort, text scaling, and accessibility settings locally.
              </p>
            </div>
          </div>

          <div className="space-y-2">
            <h2 className="text-sm font-bold text-[#173C55] flex items-center gap-2">
              <Monitor className="h-4 w-4 text-[#2384B8]" />
              <span>3D Graphics Quality Mode (Active tier: {resolvedQualityTier})</span>
            </h2>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {QUALITY_OPTIONS.map((opt) => {
                const active = qualityMode === opt.mode;
                return (
                  <button
                    key={opt.mode}
                    type="button"
                    data-testid={`quality-btn-${opt.mode}`}
                    onClick={() => setQualityMode(opt.mode)}
                    className={`rounded-xl border p-3 text-left transition ${
                      active
                        ? "border-[#2384B8] bg-[#E8F4FC] text-[#173C55]"
                        : "border-[#D9E7EF] bg-white text-[#203B4C] hover:bg-[#F5FAFE]"
                    }`}
                  >
                    <div className="text-sm font-bold">{opt.label}</div>
                    <p className="mt-1 text-xs text-[#4D6879]">{opt.desc}</p>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3 pt-2 border-t border-[#D9E7EF]">
            <label className="flex items-start gap-3 rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3.5 cursor-pointer">
              <input
                type="checkbox"
                checked={reducedMotion}
                onChange={(e) => setReducedMotion(e.target.checked)}
                data-testid="reduced-motion-toggle"
                className="mt-1 h-4 w-4 accent-[#2384B8]"
              />
              <div>
                <div className="text-sm font-semibold text-[#173C55]">Reduced Motion</div>
                <p className="text-xs text-[#4D6879]">
                  Disables automatic camera movement, micro-blinking, and crossfade delays.
                </p>
              </div>
            </label>

            <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3.5 space-y-2">
              <div className="text-sm font-semibold text-[#173C55]">Text Scale</div>
              <div className="flex gap-2">
                {([1, 1.15, 1.3] as const).map((sc) => (
                  <button
                    key={sc}
                    type="button"
                    onClick={() => setTextScale(sc)}
                    className={`rounded-lg px-3 py-1 text-xs font-semibold border ${
                      textScale === sc
                        ? "border-[#2384B8] bg-[#176188] text-white"
                        : "border-[#D9E7EF] bg-white text-[#173C55]"
                    }`}
                  >
                    {Math.round(sc * 100)}%
                  </button>
                ))}
              </div>
            </div>

            <label className="flex items-start gap-3 rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3.5 cursor-pointer">
              <input
                type="checkbox"
                checked={highContrast}
                onChange={(e) => setHighContrast(e.target.checked)}
                className="mt-1 h-4 w-4 accent-[#2384B8]"
              />
              <div>
                <div className="text-sm font-semibold text-[#173C55]">High-Contrast Borders</div>
                <p className="text-xs text-[#4D6879]">Increases border crispness across cards and interactive controls.</p>
              </div>
            </label>
          </div>

          <div className="pt-2 border-t border-[#D9E7EF] space-y-2">
            <h2 className="text-sm font-bold text-[#173C55] flex items-center gap-2">
              <Volume2 className="h-4 w-4 text-[#2384B8]" />
              <span>Offline Doctor Voice &amp; Speech Preferences</span>
            </h2>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
              <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3.5 space-y-1.5">
                <div className="font-semibold text-[#173C55]">Doctor Voice Profile</div>
                <select
                  aria-label="Doctor voice profile"
                  data-testid="settings-voice-select"
                  value={selectedVoice}
                  onChange={(e) => setPreferences({ selectedVoice: e.target.value })}
                  className="w-full rounded-lg border border-[#D9E7EF] bg-white px-2.5 py-1.5 text-xs text-[#173C55]"
                >
                  <option value="am_michael">Dr. Michael (Kokoro EN-US Male · Apache-2.0 · Model-Derived Timing)</option>
                  <option value="bm_george">Dr. George (Kokoro EN-GB Male · Apache-2.0 · Model-Derived Timing)</option>
                  <option value="af_heart">Dr. Heart (Kokoro EN-US Female · Apache-2.0 · Model-Derived Timing)</option>
                  <option value="bf_emma">Dr. Emma (Kokoro EN-GB Female · Apache-2.0 · Model-Derived Timing)</option>
                  <option value="hm_omega">Dr. Omega (Kokoro Hindi Male · Apache-2.0 · Model-Derived Timing)</option>
                  <option value="hf_alpha">Dr. Alpha (Kokoro Hindi Female · Apache-2.0 · Model-Derived Timing)</option>
                  <option value="mm_vivek">Dr. Vivek (Bol Marathi/Minglish Male · Apache-2.0 · Model-Derived Timing)</option>
                  <option value="mf_asha">Dr. Asha (Bol Marathi/Minglish Female · Apache-2.0 · Model-Derived Timing)</option>
                  <option value="en_US-ryan-medium">Ryan (Piper EN · Research-Only/Non-Commercial · Acoustic DP Sync)</option>
                  <option value="en_GB-alan-medium">Alan (Piper EN · Non-Commercial/Restricted · Acoustic DP Sync)</option>
                </select>
              </div>
              <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3.5 space-y-1.5">
                <div className="font-semibold text-[#173C55]">Speech Rate ({speechRate.toFixed(2)}x)</div>
                <input
                  type="range"
                  aria-label="Speech rate"
                  min="0.75"
                  max="1.35"
                  step="0.05"
                  value={speechRate}
                  onChange={(e) => setPreferences({ speechRate: Number(e.target.value) })}
                  className="w-full accent-[#2384B8]"
                />
              </div>
              <label className="flex items-start gap-2.5 rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={autoSpeakResponses}
                  onChange={(e) => setPreferences({ autoSpeakResponses: e.target.checked })}
                  className="mt-1 h-4 w-4 accent-[#2384B8]"
                />
                <div>
                  <div className="font-semibold text-[#173C55]">Speak Backend Questions</div>
                  <p className="text-[11px] text-[#4D6879]">Plays synthesized audio for approved backend doctor turns after consent.</p>
                </div>
              </label>
            </div>
            <label className="flex items-start gap-2.5 rounded-xl border border-[#F5D08A] bg-[#FFF8EB] p-3.5 cursor-pointer text-xs">
              <input
                type="checkbox"
                data-testid="experimental-indic-voice-toggle"
                checked={experimentalIndicVoice}
                onChange={(e) => setPreferences({ experimentalIndicVoice: e.target.checked })}
                className="mt-1 h-4 w-4 accent-[#8F5B00]"
              />
              <div>
                <div className="font-semibold text-[#8F5B00]">
                  Experimental Hindi/Marathi Voice Input (Unqualified · Default Off)
                </div>
                <p className="text-[11px] text-[#8F5B00]">
                  Hindi (31.08% WER) &amp; Marathi (51.86% WER) exceed the 20% threshold and are NOT medically qualified; typed input remains the qualified default.
                </p>
              </div>
            </label>
          </div>
        </section>
      </div>
    </AppShell>
  );
};
