import React from "react";
import { Globe } from "lucide-react";
import { InputLanguageMode, SupportedLocale, useLanguageStore } from "@/stores/languageStore";
import { translateUi } from "./i18n";

const LOCALE_OPTIONS: Array<{ code: SupportedLocale; label: string }> = [
  { code: "en", label: "EN" },
  { code: "hi", label: "हिन्दी" },
  { code: "mr", label: "मराठी" },
];

const INPUT_MODES: Array<{ code: InputLanguageMode; labelKey: string }> = [
  { code: "AUTO", labelKey: "language.auto" },
  { code: "ENGLISH", labelKey: "language.en" },
  { code: "HINDI", labelKey: "language.hi" },
  { code: "MARATHI", labelKey: "language.mr" },
];

export const LanguageSwitcherBar: React.FC = () => {
  const {
    interfaceLanguage,
    inputLanguage,
    responseLanguage,
    lastDetectedLanguage,
    lastDetectedScript,
    lastCodeSwitchDetected,
    setInterfaceLanguage,
    setInputLanguage,
    setResponseLanguage,
  } = useLanguageStore();

  const t = (k: string) => translateUi(interfaceLanguage, k);

  return (
    <div
      data-testid="language-switcher-bar"
      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#DCE8F0] bg-white px-3 py-1.5 text-[11px] shadow-xs"
    >
      <div className="flex flex-wrap items-center gap-2">
        <Globe className="h-3.5 w-3.5 text-[#226087]" aria-hidden="true" />
        <span className="font-semibold text-[#183247]">{t("language.modeLabel")}:</span>
        <div className="inline-flex rounded-full border border-[#DCE8F0] bg-[#F7FBFF] p-0.5" role="group" aria-label={t("language.interfaceLang")}>
          {LOCALE_OPTIONS.map((opt) => (
            <button
              key={opt.code}
              type="button"
              data-testid={`lang-switch-${opt.code}`}
              aria-pressed={interfaceLanguage === opt.code}
              onClick={() => {
                setInterfaceLanguage(opt.code);
                setResponseLanguage(opt.code);
              }}
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium transition ${
                interfaceLanguage === opt.code
                  ? "bg-[#216690] text-white"
                  : "text-[#183247] hover:bg-[#E1EFF8]"
              } ${opt.code !== "en" ? "font-devanagari" : ""}`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <label className="inline-flex items-center gap-1 text-[#516575]">
          <span className="sr-only">{t("language.inputLang")}</span>
          <select
            data-testid="input-language-select"
            value={inputLanguage}
            onChange={(e) => setInputLanguage(e.target.value as InputLanguageMode)}
            className="rounded-lg border border-[#DCE8F0] bg-[#F7FBFF] px-2 py-0.5 text-[11px] text-[#183247]"
          >
            {INPUT_MODES.map((m) => (
              <option key={m.code} value={m.code}>
                {t(m.labelKey)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-[#516575]">
        {lastDetectedLanguage && (
          <span
            data-testid="detected-language-badge"
            className="inline-flex items-center gap-1 rounded-full bg-[#E1EFF8] px-2 py-0.5 font-medium text-[#183247]"
          >
            {t("language.detectedPrefix")}: {lastDetectedLanguage}
            {lastDetectedScript ? ` (${lastDetectedScript})` : ""}
            {lastCodeSwitchDetected ? ` · ${t("language.codeSwitched")}` : ""}
          </span>
        )}
        <span data-testid="response-language-note" className="hidden xl:inline text-[10px] text-[#516575]">
          {t("language.switchNote")} (Resp: {responseLanguage.toUpperCase()})
        </span>
      </div>
    </div>
  );
};
