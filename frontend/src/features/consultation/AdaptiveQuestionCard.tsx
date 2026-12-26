import React, { useEffect, useState } from "react";
import { Check, HelpCircle } from "lucide-react";
import { PendingQuestion } from "@/schemas/api";
import { formatEvidenceLabel, formatValueMeaning } from "@/features/consultation/ddxplusLabels";

interface AdaptiveQuestionCardProps {
  question: PendingQuestion | null | undefined;
  busy?: boolean;
  onAnswerText: (text: string) => Promise<void> | void;
}

/**
 * Section 24 & 28 Adaptive Question Renderer:
 * Never computes or selects questions locally; supports Binary (B), Single-Choice (C),
 * Multi-Select (M), Numeric 0..10 scale (e.g. pain severity E_56), and mandatory UNKNOWN / UNCERTAIN.
 */
export const AdaptiveQuestionCard: React.FC<AdaptiveQuestionCardProps> = ({
  question,
  busy = false,
  onAnswerText,
}) => {
  const [selectedChoice, setSelectedChoice] = useState<string>("");
  const [multiChoices, setMultiChoices] = useState<string[]>([]);
  const [numericVal, setNumericVal] = useState<number>(5);

  const qEid = question?.evidence_id ?? "";
  useEffect(() => {
    setSelectedChoice("");
    setMultiChoices([]);
    setNumericVal(5);
  }, [qEid]);

  if (!question) return null;

  const qText = question.displayed_question || formatEvidenceLabel(question.question_text, question.evidence_id);
  const dtype = question.data_type.toUpperCase();
  const options = question.possible_values ?? [];
  const serverDisplay = Array.isArray((question as Record<string, unknown>).allowed_answers_display)
    ? ((question as Record<string, unknown>).allowed_answers_display as Array<{ code?: string | number; label?: string }>)
    : [];
  const serverMeanings: Record<string, string> = {};
  for (const item of serverDisplay) {
    if (item && item.code !== undefined && item.label) {
      serverMeanings[String(item.code)] = item.label;
    }
  }

  const isNumericScale =
    options.length >= 5 &&
    options.every((o) => {
      const n = typeof o === "number" ? o : Number(typeof o === "string" ? o : o.value ?? NaN);
      return Number.isFinite(n);
    });

  const normalizedOptions = options.map((opt, idx) => {
    const isPrim = typeof opt === "string" || typeof opt === "number";
    const rawCode = isPrim ? String(opt) : String(opt.value ?? opt.code ?? idx);
    const serverLbl = isPrim ? serverMeanings[rawCode] : opt.meaning || opt.label || serverMeanings[rawCode];
    const label = formatValueMeaning(rawCode, serverLbl);
    return { rawCode, label };
  });

  const handleToggleMulti = (rawCode: string) => {
    setMultiChoices((prev) => (prev.includes(rawCode) ? prev.filter((x) => x !== rawCode) : [...prev, rawCode]));
  };

  return (
    <section
      aria-label="Current adaptive consultation question"
      data-testid="adaptive-question-card"
      className="hospital-card border-[#398DC5]/45 bg-[#FFFFFF] p-4 space-y-3"
    >
      <div className="flex items-start gap-2">
        <HelpCircle className="mt-0.5 h-5 w-5 text-[#398DC5] shrink-0" aria-hidden="true" />
        <div className="min-w-0">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-[#398DC5]">
            Adaptive Question · {dtype === "B" ? "Yes / No" : dtype === "M" ? "Multiple Choice" : isNumericScale ? "Severity Scale" : "Single Choice"}
          </div>
          <h3 className="mt-0.5 text-sm font-bold text-[#183247] leading-snug">{qText}</h3>
        </div>
      </div>

      {question.reason && (
        <p className="rounded-lg bg-[#F7FBFF] px-2.5 py-1.5 text-[11px] text-[#516575]">
          <strong className="text-[#183247]">Why asked:</strong> {question.reason}
          {typeof question.expected_information_gain_bits === "number" && (
            <span> · EIG {question.expected_information_gain_bits.toFixed(3)} bits</span>
          )}
        </p>
      )}

      {/* Numeric Scale Control (e.g., 0-10 pain intensity) */}
      {isNumericScale && dtype !== "B" ? (
        <div className="space-y-2.5" data-testid="adaptive-numeric-scale">
          <div className="flex items-center justify-between text-xs">
            <span className="text-[#516575]">Selected rating:</span>
            <span className="rounded-full bg-[#E1EFF8] px-2.5 py-0.5 font-bold text-[#183247]">{numericVal} / 10</span>
          </div>
          <input
            type="range"
            aria-label={qText}
            min={Number(normalizedOptions[0]?.rawCode ?? 0)}
            max={Number(normalizedOptions[normalizedOptions.length - 1]?.rawCode ?? 10)}
            step={1}
            value={numericVal}
            onChange={(e) => setNumericVal(Number(e.target.value))}
            className="w-full accent-[#398DC5]"
          />
          <div className="flex flex-wrap gap-1">
            {normalizedOptions.map((opt) => {
              const active = String(numericVal) === opt.rawCode;
              return (
                <button
                  key={opt.rawCode}
                  type="button"
                  disabled={busy}
                  onClick={() => setNumericVal(Number(opt.rawCode))}
                  className={`rounded-lg border px-2 py-1 text-xs font-semibold ${
                    active
                      ? "border-[#398DC5] bg-[#398DC5] text-white"
                      : "border-[#DCE8F0] bg-white text-[#183247] hover:bg-[#F7FBFF]"
                  }`}
                >
                  {opt.rawCode}
                </button>
              );
            })}
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() => onAnswerText(String(numericVal))}
            className="rounded-xl bg-[#398DC5] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#2874A8] disabled:opacity-50"
          >
            Submit Rating ({numericVal})
          </button>
        </div>
      ) : dtype === "M" && normalizedOptions.length > 0 ? (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto pr-1">
            {normalizedOptions.map((opt) => {
              const active = multiChoices.includes(opt.rawCode);
              return (
                <button
                  key={opt.rawCode}
                  type="button"
                  disabled={busy}
                  aria-pressed={active}
                  title={`Code: ${opt.rawCode}`}
                  onClick={() => handleToggleMulti(opt.rawCode)}
                  className={`inline-flex items-center gap-1 rounded-xl border px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? "border-[#398DC5] bg-[#E1EFF8] text-[#183247] font-semibold"
                      : "border-[#DCE8F0] bg-white text-[#183247] hover:bg-[#F7FBFF]"
                  }`}
                >
                  {active && <Check className="h-3 w-3 text-[#398DC5]" aria-hidden="true" />}
                  <span>{opt.label}</span>
                </button>
              );
            })}
          </div>
          {multiChoices.length > 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                const textVal = multiChoices
                  .map((c) => normalizedOptions.find((o) => o.rawCode === c)?.label ?? c)
                  .join(", ");
                setMultiChoices([]);
                await onAnswerText(textVal);
              }}
              className="rounded-xl bg-[#398DC5] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#2874A8] disabled:opacity-50"
            >
              Submit Selected ({multiChoices.length})
            </button>
          )}
        </div>
      ) : (dtype === "C" || normalizedOptions.length > 0) && dtype !== "B" ? (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto pr-1">
            {normalizedOptions.map((opt) => {
              const active = selectedChoice === opt.rawCode;
              return (
                <button
                  key={opt.rawCode}
                  type="button"
                  disabled={busy}
                  title={`Code: ${opt.rawCode}`}
                  onClick={() => setSelectedChoice(opt.rawCode)}
                  className={`rounded-xl border px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? "border-[#398DC5] bg-[#E1EFF8] text-[#183247] font-semibold"
                      : "border-[#DCE8F0] bg-white text-[#183247] hover:bg-[#F7FBFF]"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
          {selectedChoice && (
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                const chosen = selectedChoice;
                setSelectedChoice("");
                await onAnswerText(chosen);
              }}
              className="rounded-xl bg-[#398DC5] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#2874A8] disabled:opacity-50"
            >
              Submit Selected Option
            </button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            disabled={busy}
            data-testid="q-answer-yes"
            onClick={() => onAnswerText("yes")}
            className="rounded-xl bg-[#398DC5] px-3 py-2 text-xs font-semibold text-white hover:bg-[#2874A8] disabled:opacity-50"
          >
            Yes
          </button>
          <button
            type="button"
            disabled={busy}
            data-testid="q-answer-no"
            onClick={() => onAnswerText("no")}
            className="rounded-xl border border-[#DCE8F0] bg-white px-3 py-2 text-xs font-semibold text-[#183247] hover:bg-[#F7FBFF] disabled:opacity-50"
          >
            No
          </button>
        </div>
      )}

      {/* Mandatory UNKNOWN & UNCERTAIN controls (never force binary guesses) */}
      <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[#DCE8F0]">
        <button
          type="button"
          disabled={busy}
          data-testid="q-answer-unknown"
          onClick={() => onAnswerText("I don't know")}
          className="flex-1 rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] px-2.5 py-1.5 text-xs font-medium text-[#183247] hover:bg-[#E1EFF8] disabled:opacity-50"
        >
          I don&apos;t know / Skip
        </button>
        <button
          type="button"
          disabled={busy}
          data-testid="q-answer-uncertain"
          onClick={() => onAnswerText("Not sure")}
          className="flex-1 rounded-xl border border-[#F5D08A] bg-[#FDF7EC] px-2.5 py-1.5 text-xs font-medium text-[#8A5E14] hover:bg-[#FBEED3] disabled:opacity-50"
        >
          Not sure / Uncertain
        </button>
      </div>
    </section>
  );
};
