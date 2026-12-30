/**
 * Conservative Numerical, Unit, Duration & Negated Quantity Review Helper (V7.0-B Section 6).
 * Highlights medically relevant quantities in Stage-A transcription review without ever silently
 * altering patient text, auto-inferring missing units, or committing confirmed observations.
 */

export type QuantityCategory =
  | "DURATION"
  | "TEMPERATURE"
  | "PAIN_SEVERITY"
  | "FREQUENCY"
  | "VITAL_MEASUREMENT"
  | "MEDICATION_DOSE"
  | "NUMBER_WORD"
  | "RANGE";

export interface ExtractedQuantityFlag {
  id: string;
  category: QuantityCategory;
  spanText: string;
  start: number;
  end: number;
  negated: boolean;
  missingUnitHint: string | null;
  clarificationPrompt: string | null;
}

const NUMBER_WORDS =
  "zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred";

const NEGATION_PREFIX_RE = /\b(no|not|never|without|zero|none|denies|denied)\s+(?:any\s+|a\s+)?$/i;

const RULES: Array<{ category: QuantityCategory; re: RegExp; missingUnitCheck?: (s: string) => string | null }> = [
  {
    category: "RANGE",
    re: new RegExp(
      `\\b(?:(?:\\d+(?:\\.\\d+)?|${NUMBER_WORDS})\\s*(?:to|or|down to|-)\\s*(?:\\d+(?:\\.\\d+)?|${NUMBER_WORDS}))\\s*(?:days?|hours?|weeks?|months?|years?|minutes?|mg|milligrams?|degrees?|°[fc]|\\/10)?\\b`,
      "gi",
    ),
  },
  {
    category: "TEMPERATURE",
    re: /\b(?:temp(?:erature)?(?:\s+(?:is|was|read|around|of))?\s+)?(\d{2,3}(?:\.\d+)?)\s*(°\s*[fc]|degrees?\s*(?:fahrenheit|celsius)?|[fc]\b)?/gi,
    missingUnitCheck: (span) => {
      const m = span.match(/(\d{2,3}(?:\.\d+)?)/);
      if (!m) return null;
      const v = Number(m[1]);
      const isTempCtx = /temp|fever|thermometer|degree|°/i.test(span);
      if (!isTempCtx && !(v >= 95 && v <= 108) && !(v >= 35 && v <= 42.5)) return "__SKIP__";
      if (!/(°\s*[fc]|fahrenheit|celsius|\b\d+(?:\.\d+)?\s*[fc]\b)/i.test(span)) {
        return "Unit missing: please confirm whether this temperature is in °F or °C.";
      }
      return null;
    },
  },
  {
    category: "PAIN_SEVERITY",
    re: /\b(?:(?:pain|severity|rated?|rating|scale(?:\s+of)?)\s+(?:is|at|a|of|around)?\s*)?(?:\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten)(?:\s*(?:\/|out of)\s*10)?\b/gi,
    missingUnitCheck: (span) => {
      const hasScale = /(?:\/|out of)\s*10/i.test(span);
      const hasCtx = /(?:pain|severity|rated?|rating|scale)/i.test(span);
      if (!hasScale && !hasCtx) return "__SKIP__";
      if (hasCtx && !hasScale) {
        return "Scale missing: please confirm if this rating is on a 0–10 scale.";
      }
      return null;
    },
  },
  {
    category: "DURATION",
    re: new RegExp(
      `\\b(?:\\d+(?:\\.\\d+)?|${NUMBER_WORDS})\\s*(?:min(?:ute)?s?|hrs?|hours?|days?|weeks?|months?|years?)\\b`,
      "gi",
    ),
  },
  {
    category: "MEDICATION_DOSE",
    re: new RegExp(
      `\\b(?:\\d+(?:\\.\\d+)?|${NUMBER_WORDS})\\s*(?:mg|milligrams?|mcg|g|grams?|ml|tablets?|pills?|capsules?|puffs?|drops?)\\b`,
      "gi",
    ),
  },
  {
    category: "VITAL_MEASUREMENT",
    re: /\b(?:bp\s*)?\d{2,3}\s*(?:\/|over)\s*\d{2,3}\b|\b\d{2,3}(?:\.\d+)?\s*(?:%|percent|bpm|beats per minute|mg\/dl|milligrams per deciliter)\b/gi,
  },
  {
    category: "FREQUENCY",
    re: new RegExp(
      `\\b(?:once|twice|thrice|(?:\\d+|${NUMBER_WORDS})\\s*(?:times?|episodes?)(?:\\s*(?:a|per)\\s*(?:day|hour|week))?)\\b`,
      "gi",
    ),
  },
  {
    category: "NUMBER_WORD",
    re: new RegExp(`\\b(?:${NUMBER_WORDS})\\b`, "gi"),
  },
];

export function analyzeTranscriptQuantities(text: string): ExtractedQuantityFlag[] {
  const input = text || "";
  if (!input.trim()) return [];
  const raw: ExtractedQuantityFlag[] = [];

  for (const rule of RULES) {
    rule.re.lastIndex = 0;
    let m: RegExpExecArray | null;
    while ((m = rule.re.exec(input)) !== null) {
      const spanText = m[0].trim();
      if (!spanText) continue;
      let missingUnitHint: string | null = null;
      if (rule.missingUnitCheck) {
        const chk = rule.missingUnitCheck(spanText);
        if (chk === "__SKIP__") continue;
        missingUnitHint = chk;
      }
      const start = m.index;
      const end = m.index + m[0].length;
      const prefix = input.slice(Math.max(0, start - 26), start);
      const negated = NEGATION_PREFIX_RE.test(prefix) || /^(?:no|zero)\b/i.test(spanText);

      // Avoid double-flagging inner sub-spans already captured by higher-priority categories
      if (raw.some((r) => start >= r.start && end <= r.end)) continue;

      let clarificationPrompt: string | null = missingUnitHint;
      if (!clarificationPrompt && rule.category === "RANGE") {
        clarificationPrompt = `Range detected ("${spanText}") — confirm approximate value rather than picking one silently.`;
      } else if (!clarificationPrompt && negated && rule.category !== "NUMBER_WORD") {
        clarificationPrompt = `Negated quantity ("${spanText}") — verify intended polarity before submitting.`;
      } else if (!clarificationPrompt && rule.category === "DURATION" && /\b(?:two|ten|2|10|three|thirteen|four|fourteen)\b/i.test(spanText)) {
        clarificationPrompt = `Duration check: verify exact number in "${spanText}" before sending to doctor.`;
      }

      raw.push({
        id: `qty_${rule.category}_${start}`,
        category: rule.category,
        spanText,
        start,
        end,
        negated,
        missingUnitHint,
        clarificationPrompt,
      });
    }
  }

  return raw.sort((a, b) => a.start - b.start);
}

/**
 * Evaluate numeric & unit equivalence strictly for offline diagnostic reporting (never modifies text).
 */
export function hasAmbiguousQuantityRisk(flags: ExtractedQuantityFlag[]): boolean {
  return flags.some((f) => Boolean(f.missingUnitHint || f.category === "RANGE" || f.negated));
}
