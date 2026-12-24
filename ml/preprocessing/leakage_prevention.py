"""Phase 2: Strict Data Leakage Prevention, Feature Availability Contract, and Locked-Split Guards."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping, FrozenSet


FORBIDDEN_TARGET_COLUMNS: FrozenSet[str] = frozenset(
    {
        "diagnosis_id",
        "diagnosis_status",
        "diagnosis_confirmation_method",
        "differential_diagnoses",
        "pathology",
        "icd10_id",
        "confirmed_diagnosis_flag",
        "original_score",
        "triage_label",
        "discharge_summary",
        "post_diagnostic_notes",
        "ground_truth_ddx",
        "unasked_evidences",
    }
)

PERMITTED_T0_FEATURES: FrozenSet[str] = frozenset(
    {
        "age",
        "sex",
        "initial_symptom_id",
        "chief_complaint",
    }
)


class LeakageViolationError(RuntimeError):
    """Raised whenever code attempts to access locked splits, forbidden target columns, or hidden evidence."""


class LockedSplitGuard:
    """Enforces isolation of locked held-out test partitions during development & calibration."""

    def __init__(self, allow_locked_test: bool = False) -> None:
        self._allow_locked_test = allow_locked_test

    def assert_split_allowed(self, split_name: str, purpose: str) -> None:
        norm = split_name.strip().lower()
        if norm == "test" and not self._allow_locked_test:
            raise LeakageViolationError(
                f"Blocked access to locked 'test' partition for purpose='{purpose}'. "
                "Locked test is reserved exclusively for final frozen evaluation."
            )
        if norm in ("test", "validate") and purpose in ("train", "fit_preprocessor", "calibrate", "estimate_priors"):
            raise LeakageViolationError(
                f"Blocked using '{norm}' partition for '{purpose}'. Fit only on permitted 'train_fit' or 'calibration' splits."
            )


def deterministic_subsplit(patient_id: str, calibration_fraction: float = 0.10) -> str:
    """Deterministically assign official train patient_id into 'train_fit' vs 'calibration' without shuffling leakage."""
    digest = hashlib.sha256(patient_id.encode("utf-8")).hexdigest()
    bucket = int(digest[:8], 16) / 0xFFFFFFFF
    return "calibration" if bucket < calibration_fraction else "train_fit"


def assert_no_target_columns(columns: list[str] | set[str]) -> None:
    cols_lower = {c.lower() for c in columns}
    overlap = cols_lower & {f.lower() for f in FORBIDDEN_TARGET_COLUMNS}
    if overlap:
        raise LeakageViolationError(f"Target leakage detected: forbidden columns present in model input: {sorted(overlap)}")


@dataclass(frozen=True)
class DisclosedState:
    """Immutable view of ONLY what the reasoning engine is allowed to observe at step t."""

    age: float | None
    sex: str | None
    initial_evidence: str | None
    observed_answers: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.observed_answers, MappingProxyType):
            object.__setattr__(self, "observed_answers", MappingProxyType(dict(self.observed_answers)))

    def copy_with_answer(self, evidence_id: str, value: Any) -> "DisclosedState":
        nxt = dict(self.observed_answers)
        nxt[evidence_id] = value
        return DisclosedState(
            age=self.age,
            sex=self.sex,
            initial_evidence=self.initial_evidence,
            observed_answers=nxt,
        )


class PatientSimulatorView:
    """Holds ground-truth patient evidence and pathology strictly isolated from the reasoning engine."""

    def __init__(
        self,
        patient_id: str,
        age: float | None,
        sex: str | None,
        initial_evidence: str,
        hidden_evidences: dict[str, Any],
        hidden_diagnosis: str,
    ) -> None:
        self.patient_id = patient_id
        self._age = age
        self._sex = sex
        self._initial_evidence = initial_evidence
        self._hidden_evidences = dict(hidden_evidences)
        self._hidden_diagnosis = hidden_diagnosis

    def initial_disclosed_state(self) -> DisclosedState:
        """Return ONLY age, sex, and initial presenting evidence (plus initial value)."""
        init_obs: dict[str, Any] = {}
        if self._initial_evidence in self._hidden_evidences:
            init_obs[self._initial_evidence] = self._hidden_evidences[self._initial_evidence]
        else:
            init_obs[self._initial_evidence] = True
        return DisclosedState(
            age=self._age,
            sex=self._sex,
            initial_evidence=self._initial_evidence,
            observed_answers=init_obs,
        )

    def answer_question(self, evidence_id: str, default_binary: Any = False) -> Any:
        """Answer ONLY the specific queried evidence_id without exposing hidden diagnosis or other answers."""
        if evidence_id in self._hidden_evidences:
            return self._hidden_evidences[evidence_id]
        return default_binary

    def verify_ground_truth_for_evaluator(self) -> str:
        """For benchmark evaluation harness ONLY (never called inside reasoning/questioning modules)."""
        return self._hidden_diagnosis
