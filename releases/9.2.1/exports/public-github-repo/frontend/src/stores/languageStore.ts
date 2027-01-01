import { create } from "zustand";
import { persist } from "zustand/middleware";

export type SupportedLocale = "en" | "hi" | "mr";
export type InputLanguageMode = "AUTO" | "ENGLISH" | "HINDI" | "MARATHI";

export interface LanguagePreferencesState {
  interfaceLanguage: SupportedLocale;
  inputLanguage: InputLanguageMode;
  responseLanguage: SupportedLocale;
  preferredVoiceByLang: Record<SupportedLocale, string>;
  autoDetectEnabled: boolean;
  transliterationAssist: boolean;
  bilingualTermsDisplay: boolean;
  lastDetectedLanguage: string | null;
  lastDetectedScript: string | null;
  lastCodeSwitchDetected: boolean;
  setInterfaceLanguage: (lang: SupportedLocale) => void;
  setInputLanguage: (mode: InputLanguageMode) => void;
  setResponseLanguage: (lang: SupportedLocale) => void;
  setPreferredVoice: (lang: SupportedLocale, voiceId: string) => void;
  setAutoDetectEnabled: (v: boolean) => void;
  setTransliterationAssist: (v: boolean) => void;
  setBilingualTermsDisplay: (v: boolean) => void;
  setDetectionMeta: (lang: string | null, script: string | null, codeSwitch: boolean) => void;
}

/**
 * Independent multilingual preferences store.
 * Switching any preference NEVER resets the assessment, mutates confirmed evidence, or creates a new session.
 */
export const useLanguageStore = create<LanguagePreferencesState>()(
  persist(
    (set) => ({
      interfaceLanguage: "en",
      inputLanguage: "AUTO",
      responseLanguage: "en",
      preferredVoiceByLang: {
        en: "am_michael",
        hi: "hm_omega",
        mr: "mm_vivek",
      },
      autoDetectEnabled: true,
      transliterationAssist: true,
      bilingualTermsDisplay: true,
      lastDetectedLanguage: null,
      lastDetectedScript: null,
      lastCodeSwitchDetected: false,
      setInterfaceLanguage: (interfaceLanguage) => set({ interfaceLanguage }),
      setInputLanguage: (inputLanguage) => set({ inputLanguage }),
      setResponseLanguage: (responseLanguage) => set({ responseLanguage }),
      setPreferredVoice: (lang, voiceId) =>
        set((st) => ({ preferredVoiceByLang: { ...st.preferredVoiceByLang, [lang]: voiceId } })),
      setAutoDetectEnabled: (autoDetectEnabled) => set({ autoDetectEnabled }),
      setTransliterationAssist: (transliterationAssist) => set({ transliterationAssist }),
      setBilingualTermsDisplay: (bilingualTermsDisplay) => set({ bilingualTermsDisplay }),
      setDetectionMeta: (lastDetectedLanguage, lastDetectedScript, lastCodeSwitchDetected) =>
        set({ lastDetectedLanguage, lastDetectedScript, lastCodeSwitchDetected }),
    }),
    {
      name: "sympakin_language_prefs_v7_1",
      partialize: (s) => ({
        interfaceLanguage: s.interfaceLanguage,
        inputLanguage: s.inputLanguage,
        responseLanguage: s.responseLanguage,
        preferredVoiceByLang: s.preferredVoiceByLang,
        autoDetectEnabled: s.autoDetectEnabled,
        transliterationAssist: s.transliterationAssist,
        bilingualTermsDisplay: s.bilingualTermsDisplay,
      }),
    },
  ),
);
