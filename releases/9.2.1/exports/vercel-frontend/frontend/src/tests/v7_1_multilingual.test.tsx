import { describe, expect, it } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import en from "@/locales/en.json";
import hi from "@/locales/hi.json";
import mr from "@/locales/mr.json";
import { translateUi, getLocaleFontClass } from "@/features/language/i18n";
import { useLanguageStore } from "@/stores/languageStore";
import { useSessionStore } from "@/stores/sessionStore";
import { LanguageSwitcherBar } from "@/features/language/LanguageSwitcherBar";

function flattenKeys(obj: Record<string, unknown>, prefix = ""): string[] {
  const out: string[] = [];
  for (const [k, v] of Object.entries(obj)) {
    const p = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === "object" && !Array.isArray(v)) {
      out.push(...flattenKeys(v as Record<string, unknown>, p));
    } else {
      out.push(p);
    }
  }
  return out.sort();
}

describe("V7.1 Multilingual Frontend & Localization", () => {
  it("maintains exact i18n key parity across en.json, hi.json, and mr.json", () => {
    const enKeys = flattenKeys(en as Record<string, unknown>);
    const hiKeys = flattenKeys(hi as Record<string, unknown>);
    const mrKeys = flattenKeys(mr as Record<string, unknown>);
    expect(hiKeys).toEqual(enKeys);
    expect(mrKeys).toEqual(enKeys);
    expect(enKeys.length).toBeGreaterThanOrEqual(55);
  });

  it("applies Devanagari font class for Hindi/Marathi and preserves UI lookups", () => {
    expect(getLocaleFontClass("en")).toBe("font-sans");
    expect(getLocaleFontClass("hi")).toBe("font-devanagari");
    expect(getLocaleFontClass("mr")).toBe("font-devanagari");
    expect(translateUi("hi", "safety.bannerTitle")).toContain("सुरक्षा");
    expect(translateUi("mr", "safety.bannerTitle")).toContain("सुरक्षा");
    expect(translateUi("mr", "evidence.unknown")).toContain("माहीत नाही");
  });

  it("switches language preferences without resetting active session state", () => {
    useSessionStore.setState({ sessionId: "sess_keep_me", sessionToken: "tok_abc" });
    render(<LanguageSwitcherBar />);
    fireEvent.click(screen.getByTestId("lang-switch-mr"));
    expect(useLanguageStore.getState().interfaceLanguage).toBe("mr");
    expect(useLanguageStore.getState().responseLanguage).toBe("mr");
    expect(useSessionStore.getState().sessionId).toBe("sess_keep_me");

    fireEvent.click(screen.getByTestId("lang-switch-hi"));
    expect(useLanguageStore.getState().interfaceLanguage).toBe("hi");
    expect(useSessionStore.getState().sessionId).toBe("sess_keep_me");

    fireEvent.change(screen.getByTestId("input-language-select"), { target: { value: "MARATHI" } });
    expect(useLanguageStore.getState().inputLanguage).toBe("MARATHI");

    // Reset clean
    fireEvent.click(screen.getByTestId("lang-switch-en"));
    fireEvent.change(screen.getByTestId("input-language-select"), { target: { value: "AUTO" } });
  });
});
