"""Phase 8 Step 280.530: non-operational condition-composition simulator.

No live resolver import is authorised. No account reads, database, or player evidence.
Source facts are taken solely from the SHA-pinned Phase 7 readiness matrix.
The simulator can label a synthetic numerical comparison MET, but a separate,
non-overridable authority gate remains UNKNOWN in EVERY reviewed quest plan.
It cannot declare real quest eligibility or authorise activation.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from scripts.osrs_phase7_readiness_matrix import build_phase7_review_readiness_matrix

ROOT = Path(__file__).resolve().parents[1]
MATRIX_SHA256 = "447eddf82ccbd2523028f8316ba4a231b17a3231edef8ff00da7d6d60dcbe494"
MATRIX_PATH = ROOT / "scripts/osrs_phase7_readiness_matrix.py"
SCOPE = "SYNTHETIC_THREE_VALUED_MODEL_NO_ELIGIBILITY_AUTHORITY"
MET = "MET_IN_SYNTHETIC_TEST_ONLY"
UNMET = "UNMET_IN_SYNTHETIC_TEST_ONLY"
UNKNOWN = "UNKNOWN_NOT_VERIFIED"
STATES = frozenset((MET, UNMET, UNKNOWN))
QP_THRESHOLDS = {
    "enlightened_journey": 20,
    "wanted": 32,
    "swan_song": 100,
    "recipe_for_disaster_freeing_sir_amik_varze": 107,
    "recipe_for_disaster_defeating_the_culinaromancer": 175,
    "while_guthix_sleeps": 180,
}


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError("Phase 8 condition simulator refused: " + reason)


def all_states(states: tuple[str, ...]) -> str:
    """Kleene 3-valued conjunction; never coerces UNKNOWN to true."""
    require(bool(states) and all(x in STATES for x in states),
            "Nonempty recognised state tuple required for ALL")
    if UNMET in states:
        return UNMET
    return MET if all(x == MET for x in states) else UNKNOWN


def any_states(states: tuple[str, ...]) -> str:
    """Kleene 3-valued disjunction for future documented alternative routes."""
    require(bool(states) and all(x in STATES for x in states),
            "Nonempty recognised state tuple required for ANY")
    if MET in states:
        return MET
    return UNMET if all(x == UNMET for x in states) else UNKNOWN


def compare_synthetic_points(required: int, supplied: int | None) -> str:
    """Pure numeric example, never verified player data or quest readiness."""
    require(type(required) is int and required > 0,
            "A documented positive Quest Points threshold is required")
    require(supplied is None or
            (type(supplied) is int and 0 <= supplied <= 1_000_000),
            "Synthetic Quest Points must be a bounded non-negative integer; not boolean")
    return (UNKNOWN if supplied is None else
            MET if supplied >= required else UNMET)


@dataclass(frozen=True, slots=True)
class ConditionTrace:
    code: str
    state: str
    detail: str
    source: str = "FROZEN_REVIEW_OR_SYNTHETIC_INPUT_NOT_PLAYER_EVIDENCE"
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class HypotheticalQuestPlan:
    quest_id: str
    catalogue_scope: str
    condition_traces: tuple[ConditionTrace, ...]
    all_conditions_state: str
    required_points: int | None
    synthetic_points: int | None
    status: str = "REVIEW_MODEL_ONLY_NOT_AUTHORISED"
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False

    def trace(self, code: str) -> ConditionTrace:
        for item in self.condition_traces:
            if item.code == code:
                return item
        raise KeyError("Condition not in this synthetic plan: " + str(code))


@dataclass(frozen=True, slots=True)
class HypotheticalConditionModel:
    plans: tuple[HypotheticalQuestPlan, ...]
    scope: str = SCOPE
    original_live_count: int = 151
    original_preview_count: int = 61
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False

    def for_quest(self, quest_id: str) -> HypotheticalQuestPlan:
        for plan in self.plans:
            if plan.quest_id == quest_id:
                return plan
        raise KeyError("Quest outside reviewed model: " + str(quest_id))


def build_hypothetical_condition_model(
    *, quest_id: str | None = None,
    synthetic_points: int | None = None,
) -> HypotheticalConditionModel:
    """Only synthetic, unverified Quest Points input; no player data or eligibility.

    `quest_id` narrows scope, never bypasses original blocker or authority gate.
    A supplied count may be above a numeric threshold, but every plan retains
    an UNKNOWN authority condition and cannot become a MET plan.
    """
    require(synthetic_points is None or
            (type(synthetic_points) is int and 0 <= synthetic_points <= 1_000_000),
            "Synthetic Quest Points must be a bounded non-negative integer; not boolean")
    require(quest_id is None or (type(quest_id) is str and bool(quest_id)),
            "Quest ID must be a nonempty string or omitted")
    require(MATRIX_PATH.is_file() and
            sha256(MATRIX_PATH.read_bytes()).hexdigest() == MATRIX_SHA256,
            "Readiness matrix fingerprint changed")
    matrix = build_phase7_review_readiness_matrix()
    require(len(matrix.records) == 74 and matrix.counts()["live_review_only"] == 13 and
            matrix.counts()["preview_only"] == 61 and
            matrix.counts()["records_authorised_for_new_eligibility"] == 0 and
            not matrix.activation_authorised and
            not matrix.automatic_eligibility_authorised and
            not matrix.player_evidence_verified,
            "Upstream evidence or scope no longer fail-closed")
    found_qp = {r.quest_id: r.required_quest_points_unverified
                for r in matrix.records if r.required_quest_points_unverified is not None}
    require(found_qp == QP_THRESHOLDS, "Frozen Quest Points threshold inventory changed")
    if quest_id is not None:
        source_records = (matrix.for_quest(quest_id),)
    else:
        require(synthetic_points is None, "A synthetic count requires an explicit quest ID")
        source_records = matrix.records
    plans = []
    for record in source_records:
        require(not record.player_evidence_verified and not record.activation_authorised and
                not record.automatic_eligibility_authorised and
                record.location in ("EXISTING_LIVE", "PREVIEW_ONLY"),
                "Invalid reviewed record authority boundary: " + record.quest_id)
        required = record.required_quest_points_unverified
        require(synthetic_points is None or required is not None,
                "Quest has no recorded Quest Points threshold: " + record.quest_id)
        checks = []
        if required is not None:
            points_status = compare_synthetic_points(required, synthetic_points)
            checks.append(ConditionTrace(
                "QUEST_POINTS_SYNTHETIC_COMPARISON", points_status,
                f"Frozen threshold {required}; hypothetical number "
                f"{synthetic_points if synthetic_points is not None else 'not supplied'}; "
                "never verified player points"))
        boundary_fields = (
            ("UNKNOWN_BOOSTABILITY", bool(record.unknown_boostability_skills)),
            ("UNKNOWN_SKILL_START_TIME", bool(record.unknown_skill_start_flags)),
            ("UNKNOWN_PREREQUISITE_START_TIME", bool(record.unknown_prerequisite_start_flags)),
            ("UNMEASURED_ACCESS", record.unmeasured_access_count > 0),
            ("PREVIEW_ONLY_PREREQUISITES", bool(record.parsed_preview_only_prerequisites)),
            ("HISTORICAL_UNRESOLVED_FINDINGS", bool(record.unresolved_finding_codes)),
            ("MISSING_PARSER_EDGES", bool(record.parser_omission_codes)),
            ("STARTED_OR_PARTIAL_MILESTONES", bool(record.started_or_inherited_finding_codes)),
            ("SOURCE_DISPUTE", bool(record.source_dispute_codes)),
            ("ALTERNATIVE_SKILL_ROUTE", bool(record.optional_skill_routes_unverified)),
            ("MULTI_STAGE_SKILL_CHECKPOINTS", bool(record.multi_stage_skill_pairs)),
            ("LIVE_BOOSTABILITY_METADATA_GAP", record.live_boostability_metadata_missing),
        )
        checks.extend(ConditionTrace(code, UNKNOWN,
                        "Existing frozen requirement is unmeasured/unresolved; cannot infer fulfilment")
                      for code, active in boundary_fields if active)
        checks.append(ConditionTrace(
            "INDEPENDENT_NEW_ELIGIBILITY_AUTHORISATION", UNKNOWN,
            "No new quest eligibility authorisation granted, even for already-live reviewed quests"))
        require(len(checks) == len({x.code for x in checks}) and
                checks[-1].code == "INDEPENDENT_NEW_ELIGIBILITY_AUTHORISATION",
                "Every reviewed plan must retain the non-overridable authorisation gate")
        state = all_states(tuple(x.state for x in checks))
        require(state != MET, "Synthetic model must never claim all requirements met")
        plans.append(HypotheticalQuestPlan(
            quest_id=record.quest_id, catalogue_scope=record.location,
            condition_traces=tuple(checks), all_conditions_state=state,
            required_points=required, synthetic_points=synthetic_points))
    result = HypotheticalConditionModel(tuple(plans))
    require((len(result.plans) == 74 if quest_id is None else len(result.plans) == 1)
            and not result.activation_authorised and
            not result.automatic_eligibility_authorised and
            not result.player_evidence_verified and
            all(p.all_conditions_state in (UNKNOWN, UNMET) and
                not p.activation_authorised and
                not p.automatic_eligibility_authorised and
                not p.player_evidence_verified for p in result.plans),
            "Simulation escaped the non-operational boundary")
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="Offline synthetic condition model; NEVER eligibility")
    ap.add_argument("--quest", metavar="QUEST_ID")
    ap.add_argument("--synthetic-points", type=int,
                    help="Hypothetical integer only; NOT verified player evidence")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    model = build_hypothetical_condition_model(
        quest_id=args.quest, synthetic_points=args.synthetic_points)
    if args.json:
        from dataclasses import asdict
        print(json.dumps({
            "scope": model.scope,
            "player_evidence_verified": False,
            "activation_authorised": False,
            "automatic_eligibility_authorised": False,
            "plans": [asdict(p) for p in model.plans],
        }, indent=2, sort_keys=True))
    else:
        print("STEP 280.530 - SYNTHETIC THREE-VALUED CONDITION MODEL")
        print(f"Reviewed plans: {len(model.plans)}; live catalogue 151; preview-only 61")
        print("Any ALL/ANY logical expression with UNKNOWN remains fail-closed")
        for p in model.plans if args.quest else ():
            print(f"  {p.quest_id}: {p.all_conditions_state}")
            for trace in p.condition_traces:
                print(f"    {trace.code}: {trace.state} | {trace.detail}")
        print("Verified player evidence: NO; new eligibility/activation: NOT AUTHORISED")
        print("STEP 280.530: PASS - SIMULATION ONLY")


if __name__ == "__main__":
    main()
