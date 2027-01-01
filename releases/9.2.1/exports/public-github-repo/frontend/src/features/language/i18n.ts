import en from "../../locales/en.json";
import hi from "../../locales/hi.json";
import mr from "../../locales/mr.json";
import type { SupportedLocale } from "../../stores/languageStore";

type Dict = Record<string, unknown>;
const BUNDLES: Record<SupportedLocale, Dict> = { en, hi, mr };

function getPath(obj: Dict, path: string): string | undefined {
  const parts = path.split(".");
  let cur: unknown = obj;
  for (const p of parts) {
    if (cur && typeof cur === "object" && p in (cur as Dict)) {
      cur = (cur as Dict)[p];
    } else {
      return undefined;
    }
  }
  return typeof cur === "string" ? cur : undefined;
}

export function translateUi(locale: SupportedLocale, key: string): string {
  return getPath(BUNDLES[locale] ?? BUNDLES.en, key) ?? getPath(BUNDLES.en, key) ?? key;
}

export function getLocaleFontClass(locale: SupportedLocale): string {
  return locale === "hi" || locale === "mr" ? "font-devanagari" : "font-sans";
}
