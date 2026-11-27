"""Phase 8 Step 280.531: pure hypothetical route and staged-checkpoint tests.

Strictly NON-OPERATIONAL: no player data, eligibility, quest activation, DB or live
resolver changes. Supplied levels and route choices are synthetic test values.
Source disagreements and unmeasured access remain independent unknown blockers.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from scripts.osrs_phase7_conditional_routes_evidence import build_phase7_conditional_route_report
from scripts.osrs_phase7_boostability_evidence import build_phase7_boostability_report
from scripts.osrs_phase8_condition_simulator import (
    MET, UNMET, UNKNOWN, all_states, any_states,
)

ROOT = Path(__file__).resolve().parents[1]
PREDECESSOR_SHA256 = {
    "scripts/osrs_phase7_conditional_routes_evidence.py": "a9f4ffce2646a0c0993fcd0450a7bf1206e38b44167fca0f3dae063a4d99cefa",
    "scripts/osrs_phase7_boostability_evidence.py": "99fa63169bec38599fea5172d4ad1999aae16524146c64f1226d32506dc57a9a",
    "scripts/osrs_phase8_condition_simulator.py": "e2a8697a4e7333b580ccc6fb5cb90ef3db0f721b82d78313f84b2611192a707c",
}
ROUTE_IDS = frozenset({
    "enakhras_lament", "miniquest_curse_of_the_empty_lord",
    "my_arms_big_adventure", "rag_and_bone_man_ii", "rum_deal",
})
STAGE_QUEST_ID = "darkness_of_hallowvale"
NOT_AUTHORISED = "SYNTHETIC_COMPARISON_ONLY_NOT_ELIGIBILITY"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError("Phase 8 route/stage simulation refused: " + message)


def compare_synthetic_level(required: int, supplied: int | None) -> str:
    """Compare *hypothetical effective* skill levels; not proof of boostability."""
    require(type(required) is int and required > 0, "positive source skill requirement required")
    require(supplied is None or
            (type(supplied) is int and 0 <= supplied <= 1_000_000),
            "synthetic level must be a bounded non-negative integer, not boolean")
    return UNKNOWN if supplied is None else (MET if supplied >= required else UNMET)


def synthetic_choice_state(supplied: bool | None) -> str:
    """Hypothetical choice is never verified alternate route evidence."""
    require(supplied is None or type(supplied) is bool,
            "synthetic alternative must be explicitly true/false/unknown")
    return UNKNOWN if supplied is None else (MET if supplied else UNMET)


@dataclass(frozen=True, slots=True)
class RouteSimulation:
    quest_id: str
    source_skill: str
    listed_skill_level: int
    source_boostable: str
    source_required_to_start: str
    exact_bypass_source_marker: str
    source_access_detail: str
    synthetic_level_state: str
    synthetic_other_route_state: str
    synthetic_any_state: str
    overall_state: str
    authorisation_gate_state: str = UNKNOWN
    status: str = NOT_AUTHORISED
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class CheckpointSimulation:
    skill: str
    start_level: int
    start_boostability: str
    later_level: int
    later_boostability: str
    exact_source_footnote: str
    synthetic_start_state: str
    synthetic_later_state: str
    synthetic_both_checkpoints_state: str


@dataclass(frozen=True, slots=True)
class StageSimulation:
    quest_id: str
    checkpoints: tuple[CheckpointSimulation, ...]
    synthetic_four_checkpoints_state: str
    overall_state: str
    source_boostability_dispute_unresolved: bool = True
    authorisation_gate_state: str = UNKNOWN
    status: str = NOT_AUTHORISED
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def verify_evidence() -> tuple[dict, tuple]:
    """Read only independently reviewed evidence, refusing modified inputs."""
    for name, expected in PREDECESSOR_SHA256.items():
        path = ROOT / name
        require(path.is_file() and sha256(path.read_bytes()).hexdigest() == expected,
                "protected source fingerprint changed: " + name)
    routes = build_phase7_conditional_route_report()
    boost = build_phase7_boostability_report()
    require(len(routes.records) == 61 and len(boost.records) == 74 and
            not routes.player_evidence_verified and not boost.player_evidence_verified and
            not routes.activation_authorised and not boost.activation_authorised and
            not routes.automatic_eligibility_authorised and not boost.automatic_eligibility_authorised,
            "source evidence no longer fail-closed")
    by_id = {r.quest_id: r for r in routes.records if r.alternatives}
    require(set(by_id) == ROUTE_IDS and len(by_id) == 5 and
            all(len(r.alternatives) == 1 and r.has_broad_route_review_flag and
                not r.player_evidence_verified and not r.activation_authorised and
                not r.automatic_eligibility_authorised for r in by_id.values()),
            "documented nonmandatory skill alternatives changed")
    dark = boost.for_quest(STAGE_QUEST_ID)
    require(dark.scope == "EXISTING_LIVE_REVIEW_ONLY" and
            dark.live_boostability_metadata_missing and
            {f.code for f in dark.source_conflicts} ==
              {"CROSS_PAGE_BOOSTABILITY_DISCREPANCY"} and
            len(dark.conditional_stage_checks) == 2 and
            not dark.player_evidence_verified and not dark.activation_authorised and
            not dark.automatic_eligibility_authorised,
            "Darkness frozen dual-checkpoint evidence changed")
    stage_pairs = tuple(sorted(dark.conditional_stage_checks, key=lambda s:s.skill))
    require(tuple((s.skill, s.start_level, s.start_boostability,
                   s.later_level, s.later_boostability) for s in stage_pairs) == (
            ("agility",26,"boostable",25,"unboostable"),
            ("thieving",22,"boostable",22,"unboostable")),
            "Darkness dual-stage thresholds changed")
    return by_id, stage_pairs


def simulate_route(quest_id: str, *, synthetic_effective_level: int | None = None,
                   synthetic_other_route: bool | None = None,
                   ) -> RouteSimulation:
    """An ANY test between two hypothetical route observations, never quest readiness.

    This is a *mathematical* alternative case. For conditional/optional skills,
    it does not assert that a substitute route is accessible or even necessary.
    """
    require(isinstance(quest_id,str) and quest_id in ROUTE_IDS,
            "a listed source-supported optional route quest is required")
    rows = verify_evidence()[0]
    require(set(rows) == ROUTE_IDS, "optional route source inventory changed")
    item = rows[quest_id].alternatives[0]
    require(not item.is_compulsory_direct_skill and not item.activation_authorised and
            not item.automatic_eligibility_authorised and
            item.player_evidence_status == "NOT_OBSERVED_OR_VERIFIED",
            "source optional route was treated as mandatory or verified")
    skill = compare_synthetic_level(item.listed_level, synthetic_effective_level)
    bypass = synthetic_choice_state(synthetic_other_route)
    combined = any_states((skill,bypass))
    overall = all_states((combined,UNKNOWN))
    require(overall != MET, "synthetic alternative escaped eligibility gate")
    return RouteSimulation(
        quest_id=quest_id, source_skill=item.skill,
        listed_skill_level=item.listed_level, source_boostable=item.listed_boostability,
        source_required_to_start=item.listed_start_flag,
        exact_bypass_source_marker=item.source_bypass_marker,
        source_access_detail=item.source_condition_detail,
        synthetic_level_state=skill, synthetic_other_route_state=bypass,
        synthetic_any_state=combined,overall_state=overall,
    )


def simulate_darkness_stages(*, synthetic_start_agility: int | None = None,
                             synthetic_later_base_agility: int | None = None,
                             synthetic_start_thieving: int | None = None,
                             synthetic_later_base_thieving: int | None = None,
                             ) -> StageSimulation:
    """Two distinct source checkpoints per skill. Later inputs mean UNBOOSTED base.

    The original source discrepancy remains unresolved, even if synthetic checks
    all pass. The separate unknown authorisation gate always remains present.
    """
    rows = verify_evidence()[1]
    require(len(rows)==2 and tuple(x.skill for x in rows)==("agility","thieving"),
            "Darkness checkpoint source inventory changed")
    supplied = {
        "agility":(synthetic_start_agility,synthetic_later_base_agility),
        "thieving":(synthetic_start_thieving,synthetic_later_base_thieving),
    }
    stages=[]
    for s in rows:
        require(s.both_checkpoints_required_to_be_modelled and
                (s.start_boostability,s.later_boostability)==("boostable","unboostable"),
                "stage-specific source checkpoint definition changed")
        start, later = supplied[s.skill]
        start_state = compare_synthetic_level(s.start_level,start)
        later_state = compare_synthetic_level(s.later_level,later)
        stages.append(CheckpointSimulation(
            skill=s.skill,start_level=s.start_level,
            start_boostability=s.start_boostability,later_level=s.later_level,
            later_boostability=s.later_boostability,
            exact_source_footnote=s.exact_footnote_source,
            synthetic_start_state=start_state,synthetic_later_state=later_state,
            synthetic_both_checkpoints_state=all_states((start_state,later_state)),
        ))
    total=all_states(tuple(s.synthetic_both_checkpoints_state for s in stages))
    overall=all_states((total, UNKNOWN))
    require(overall!=MET,"synthetic stages escaped eligibility gate")
    return StageSimulation(STAGE_QUEST_ID,tuple(stages),total,overall)


def main() -> None:
    ap=argparse.ArgumentParser(description="Offline synthetic route/stage comparisons; NEVER eligibility")
    group=ap.add_mutually_exclusive_group()
    group.add_argument("--route", choices=sorted(ROUTE_IDS))
    group.add_argument("--darkness",action="store_true")
    ap.add_argument("--synthetic-effective-level",type=int)
    ap.add_argument("--synthetic-other-route",choices=("true","false","unknown"))
    ap.add_argument("--synthetic-start-agility",type=int)
    ap.add_argument("--synthetic-later-base-agility",type=int)
    ap.add_argument("--synthetic-start-thieving",type=int)
    ap.add_argument("--synthetic-later-base-thieving",type=int)
    ap.add_argument("--json",action="store_true")
    args=ap.parse_args()
    from dataclasses import asdict
    route_values=(args.synthetic_effective_level,args.synthetic_other_route)
    stage_values=(args.synthetic_start_agility,args.synthetic_later_base_agility,
                  args.synthetic_start_thieving,args.synthetic_later_base_thieving)
    require(not(args.darkness and any(x is not None for x in route_values)) and
            not(args.route is not None and any(x is not None for x in stage_values)) and
            not(args.route is None and args.darkness is False and
                any(x is not None for x in route_values+stage_values)),
            "synthetic inputs require the matching route or stage selection")
    if args.route:
        alt={"true":True,"false":False,"unknown":None,None:None}[args.synthetic_other_route]
        record=simulate_route(args.route,synthetic_effective_level=args.synthetic_effective_level,
                              synthetic_other_route=alt)
        output=asdict(record)
    elif args.darkness:
        record=simulate_darkness_stages(
            synthetic_start_agility=args.synthetic_start_agility,
            synthetic_later_base_agility=args.synthetic_later_base_agility,
            synthetic_start_thieving=args.synthetic_start_thieving,
            synthetic_later_base_thieving=args.synthetic_later_base_thieving)
        output=asdict(record)
    else:
        routes,stages=verify_evidence()
        output={"five_source_optional_routes":sorted(routes),
                "darkness_checkpoints":list(s.skill for s in stages),
                "authorisation_gate":"UNKNOWN_NOT_VERIFIED",
                "player_evidence_verified":False,
                "activation_authorised":False,
                "automatic_eligibility_authorised":False}
    if args.json:
        print(json.dumps(output,sort_keys=True,indent=2))
    else:
        print("STEP 280.531 - PURE HYPOTHETICAL ROUTE AND MULTI-STAGE SIMULATION")
        print(json.dumps(output,sort_keys=True,indent=2))
        print("Independent eligibility authorisation: NOT GRANTED")
        print("Verified player evidence: NO; live resolver additions: ZERO")
        print("STEP 280.531: PASS - SIMULATION ONLY")

if __name__ == "__main__":
    main()
