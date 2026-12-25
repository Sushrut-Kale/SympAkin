import React, { useState } from "react";
import { HelpCircle } from "lucide-react";
import { PendingQuestion } from "@/schemas/api";

interface AdaptiveQuestionCardProps {
  question: PendingQuestion | null | undefined;
  busy?: boolean;
  onAnswerText: (text: string) => Promise<void> | void;
}

/**
 * Section 28 Dynamic Adaptive Question Renderer:
 * Never computes or selects questions locally; always displays UNKNOWN and UNCERTAIN choices
 * alongside schema-defined Binary (B), Categorical (C), or Multiple-Choice (M) answers.
 */
export const AdaptiveQuestionCard: React.FC<AdaptiveQuestionCardProps> = ({
  question,
  busy = false,
  onAnswerText,
}) => {
  const [selectedChoice, setSelectedChoice] = useState<string>("");

  if (!question) return null;

  const qText = question.displayed_question || question.question_text;
  const dtype = question.data_type.toUpperCase();
  const options = question.possible_values ?? [];

  return (
    <section
      aria-label="Current adaptive consultation question"
      data-testid="adaptive-question-card"
      className="hospital-card border-[#2384B8]/40 bg-[#FFFFFF] p-4 space-y-3"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <HelpCircle className="mt-0.5 h-5 w-5 text-[#2384B8] shrink-0" aria-hidden="true" />
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wide text-[#2384B8]">
              Adaptive Question · Type {dtype}
            </div>
            <h3 className="mt-0.5 text-sm font-bold text-[#173C55] leading-snug">{qText}</h3>
          </div>
        </div>
      </div>

      {question.reason && (
        <p className="rounded-lg bg-[#F5FAFE] px-2.5 py-1.5 text-[11px] text-[#4D6879]">
          <strong className="text-[#173C55]">Why asked:</strong> {question.reason}
          {typeof question.expected_information_gain_bits === "number" && (
            <span> · EIG {question.expected_information_gain_bits.toFixed(3)} bits</span>
          )}
        </p>
      )}

      {/* Categorical / Multiple-Choice Option Controls */}
      {(dtype === "C" || dtype === "M" || options.length > 0) && dtype !== "B" ? (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-1.5">
            {options.map((opt, idx) => {
              const isPrim = typeof opt === "string" || typeof opt === "number";
              const label = isPrim ? String(opt) : opt.meaning || opt.label || String(opt.code ?? opt.value ?? idx);
              const val = isPrim ? String(opt) : String(opt.value ?? opt.code ?? label);
              const active = selectedChoice === val;
              return (
                <button
                  key={`${idx}-${val}`}
                  type="button"
                  disabled={busy}
                  onClick={() => setSelectedChoice(val)}
                  className={`rounded-xl border px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? "border-[#2384B8] bg-[#E8F4FC] text-[#173C55] font-semibold"
                      : "border-[#D9E7EF] bg-white text-[#203B4C] hover:bg-[#F5FAFE]"
                  }`}
                >
                  {label}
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
              className="rounded-xl bg-[#2384B8] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#1B6E9B] disabled:opacity-50"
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
            className="rounded-xl bg-[#2384B8] px-3 py-2 text-xs font-semibold text-white hover:bg-[#1B6E9B] disabled:opacity-50"
          >
            Yes
          </button>
          <button
            type="button"
            disabled={busy}
            data-testid="q-answer-no"
            onClick={() => onAnswerText("no")}
            className="rounded-xl border border-[#D9E7EF] bg-white px-3 py-2 text-xs font-semibold text-[#173C55] hover:bg-[#F5FAFE] disabled:opacity-50"
          >
            No
          </button>
        </div>
      )}

      {/* Mandatory UNKNOWN & UNCERTAIN controls (Section 28 — never force guessing!) */}
      <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-[#D9E7EF]">
        <button
          type="button"
          disabled={busy}
          data-testid="q-answer-unknown"
          onClick={() => onAnswerText("I don't know")}
          className="flex-1 rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] px-2.5 py-1.5 text-xs font-medium text-[#203B4C] hover:bg-[#E8F4FC] disabled:opacity-50"
        >
          I don&apos;t know / Skip
        </button>
        <button
          type="button"
          disabled={busy}
          data-testid="q-answer-uncertain"
          onClick={() => onAnswerText("Not sure")}
          className="flex-1 rounded-xl border border-[#F5D08A] bg-[#FDF7EC] px-2.5 py-1.5 text-xs font-medium text-[#8F651C] hover:bg-[#FBEED3] disabled:opacity-50"
        >
          Not sure / Uncertain
        </button>
      </div>
    </section>
  );
};
