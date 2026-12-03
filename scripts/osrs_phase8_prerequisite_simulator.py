"""Phase 8 Step 280.533: synthetic recorded-prerequisite references and parser omissions.

NON-OPERATIONAL: supplied Booleans are unverified hypothetical reference
markers, NEVER proof of a quest being started or completed. Only the original
frozen parsed direct prerequisite IDs may be simulated. Missing source links
stay unparsed and UNKNOWN. No live eligibility or activation is authorised.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

from scripts.osrs_phase7_source_integrity_evidence import build_phase7_source_integrity_report
from scripts.osrs_phase7_start_progress_evidence import build_phase7_start_progress_report
from scripts.osrs_phase8_condition_simulator import MET, UNMET, UNKNOWN, all_states

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "scripts/osrs_phase7_source_integrity_evidence.py": "56a76fb7dfd499304a7abe296fc2b2867e7d0f34855322676258a7589e875f1e",
    "scripts/osrs_phase7_start_progress_evidence.py": "bffbff2fc62b2950463148f05c326b9745718cae19fa6b2ef52f2eabdf910c0a",
    "scripts/osrs_phase8_condition_simulator.py": "e2a8697a4e7333b580ccc6fb5cb90ef3db0f721b82d78313f84b2611192a707c",
    "scripts/osrs_phase8_progress_simulator.py": "3430f515c195d828cd07e6f25d7ca27fcfecbf64c547b1899400cf8c8cd80718",
}
REPORT_SCOPE = "SYNTHETIC_PARSED_REFERENCE_ONLY_NO_PLAYER_EVIDENCE_OR_ELIGIBILITY"


def require(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError("Step 280.533 refused hypothetical prerequisite input: " + why)


def synthetic_reference_state(supplied: bool | None) -> str:
    """Boolean test marker only; semantics of start/completion are NOT assumed."""
    require(supplied is None or type(supplied) is bool,
            "Only a Boolean or unknown may be used as a hypothetical marker")
    return UNKNOWN if supplied is None else MET if supplied else UNMET


@dataclass(frozen=True, slots=True)
class ParsedReferenceComparison:
    prerequisite_quest_id: str
    original_source_start_token: str | None
    is_preview_only_prerequisite: bool
    synthetic_reference_state: str
    meaning_of_source_start_token: str = "FROZEN_REQUIREMENT_METADATA_NOT_PLAYER_OBSERVATION"
    observation_kind: str = "SYNTHETIC_REFERENCE_MARKER_NOT_STARTED_OR_COMPLETED_QUEST"
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class UnparsedSourceLink:
    finding_code: str
    original_source_detail: str
    original_source_line: int | None
    original_evidence_urls: tuple[str, ...]
    state: str = UNKNOWN
    graph_edge_inserted: bool = False
    target_quest_id_inferred: bool = False
    player_evidence_verified: bool = False


@dataclass(frozen=True, slots=True)
class HypotheticalPrerequisitePlan:
    quest_id: str
    parsed_references: tuple[ParsedReferenceComparison, ...]
    unparsed_source_links: tuple[UnparsedSourceLink, ...]
    original_parsed_direct_quest_ids: tuple[str, ...]
    synthetic_parsed_reference_state: str
    overall_state: str
    status: str = "SYNTHETIC_PREREQUISITE_MARKERS_NOT_PLAYER_EVIDENCE"
    original_prerequisite_graph_modified: bool = False
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    independent_authorisation_gate_state: str = UNKNOWN


@dataclass(frozen=True, slots=True)
class HypotheticalPrerequisiteInventory:
    reviewed_preview_quest_count: int
    quests_with_preview_only_direct_prerequisites: int
    original_staged_to_staged_direct_edges: int
    quests_with_parser_omissions: int
    original_parser_omission_count: int
    unknown_prerequisite_flag_quest_count: int
    original_live_count: int = 151
    player_evidence_verified: bool = False
    original_prerequisite_graph_modified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def verify_source() -> tuple[dict, dict, HypotheticalPrerequisiteInventory]:
    """Verifies exact upstream bytes and immutable source/report semantics."""
    for name, expected in PINS.items():
        path = ROOT / name
        require(path.is_file() and sha256(path.read_bytes()).hexdigest() == expected,
                "Protected evidence fingerprint changed: " + name)
    integrity = build_phase7_source_integrity_report()
    start = build_phase7_start_progress_report()
    source_map = {r.quest_id: r for r in integrity.records}
    start_map = {r.quest_id: r for r in start.records}
    require(len(source_map) == len(start_map) == len(integrity.records) == 61
            and set(source_map) == set(start_map)
            and not integrity.activation_authorised
            and not integrity.automatic_eligibility_authorised
            and not integrity.player_evidence_verified
            and not integrity.prerequisite_graph_modified
            and not start.activation_authorised
            and not start.automatic_eligibility_authorised
            and not start.player_progress_verified,
            "Immutable preview-only evidence scope is changed")
    for quest_id, r in source_map.items():
        flags = {f.source_key: f.original_token for f in start_map[quest_id].flags
                 if f.kind == "prerequisite_start_flags"}
        require(not flags or set(flags) == set(r.parsed_direct_prerequisites),
                "Recorded start flags and parsed references differ: " + quest_id)
        require(len(r.parsed_direct_prerequisites) == len(set(r.parsed_direct_prerequisites))
                and set(r.preview_only_parsed_prerequisites) <= set(r.parsed_direct_prerequisites)
                and start_map[quest_id].status == "PREVIEW_ONLY_NOT_AUTHORISED"
                and not r.player_evidence_verified
                and not r.activation_authorised
                and not r.automatic_eligibility_authorised
                and not r.missing_links_inferred_as_prerequisites,
                "Original parsed prerequisite boundary altered: " + quest_id)
    inventory = HypotheticalPrerequisiteInventory(
        reviewed_preview_quest_count=len(source_map),
        quests_with_preview_only_direct_prerequisites=sum(bool(r.preview_only_parsed_prerequisites)
                                                         for r in source_map.values()),
        original_staged_to_staged_direct_edges=sum(len(r.preview_only_parsed_prerequisites)
                                                   for r in source_map.values()),
        quests_with_parser_omissions=sum(bool(r.parser_omissions) for r in source_map.values()),
        original_parser_omission_count=sum(len(r.parser_omissions) for r in source_map.values()),
        unknown_prerequisite_flag_quest_count=start.quest_count(
            "prerequisite_start_flags", unknown_only=True),
    )
    require((inventory.reviewed_preview_quest_count,
             inventory.quests_with_preview_only_direct_prerequisites,
             inventory.original_staged_to_staged_direct_edges,
             inventory.quests_with_parser_omissions,
             inventory.original_parser_omission_count,
             inventory.unknown_prerequisite_flag_quest_count)
            == (61, 27, 44, 5, 6, 33),
            "Frozen prerequisite counts changed")
    return source_map, start_map, inventory


def simulate_parsed_prerequisites(quest_id: str, *,
                                  synthetic_references: dict[str, bool | None] | None = None,
                                  ) -> HypotheticalPrerequisitePlan:
    """Simulate markers only on EXISTING parsed reference IDs, never missing links.

    A hypothetical true marker never establishes quest completion or start;
    any original source start flag remains unverified, and the independent
    authorisation gate is ALWAYS UNKNOWN.
    """
    require(type(quest_id) is str and bool(quest_id), "Non-empty quest ID required")
    require(synthetic_references is None or type(synthetic_references) is dict,
            "Hypothetical reference markers must be a dictionary or omitted")
    source_map, start_map, _ = verify_source()
    require(quest_id in source_map, "Quest is not preview-only: " + quest_id)
    r = source_map[quest_id]
    observations = {} if synthetic_references is None else synthetic_references
    require(all(type(k) is str and bool(k) and k in r.parsed_direct_prerequisites
                for k in observations),
            "Cannot simulate an unparsed link or invented prerequisite")
    require(all(type(v) is bool or v is None for v in observations.values()),
            "Hypothetical reference must be true, false or unknown")
    flags = {f.source_key: f.original_token for f in start_map[quest_id].flags
             if f.kind == "prerequisite_start_flags"}
    parsed = tuple(ParsedReferenceComparison(
        prerequisite_quest_id=ref,
        original_source_start_token=flags.get(ref),
        is_preview_only_prerequisite=ref in r.preview_only_parsed_prerequisites,
        synthetic_reference_state=synthetic_reference_state(observations.get(ref)),
    ) for ref in r.parsed_direct_prerequisites)
    missing = tuple(UnparsedSourceLink(
        finding_code=f.code, original_source_detail=f.exact_detail,
        original_source_line=f.source_line, original_evidence_urls=f.evidence_refs,
    ) for f in r.parser_omissions)
    # With zero original edges there is no grounds for treating prerequisites MET.
    parsed_state = (all_states(tuple(p.synthetic_reference_state for p in parsed))
                    if parsed else UNKNOWN)
    # Missing links and authorisation are always UNKNOWN. A false hypothetical
    # source reference can still produce UNMET as a pure logical demonstration.
    overall_state = all_states((parsed_state, *(link.state for link in missing), UNKNOWN))
    require(overall_state != MET and
            tuple(p.prerequisite_quest_id for p in parsed) == r.parsed_direct_prerequisites
            and len(missing) == len(r.parser_omissions)
            and all(not p.player_evidence_verified and not p.activation_authorised
                    and not p.automatic_eligibility_authorised for p in parsed)
            and all(not f.graph_edge_inserted and not f.target_quest_id_inferred
                    and not f.player_evidence_verified for f in missing),
            "Synthetic input escaped the immutable source/authorisation boundary")
    return HypotheticalPrerequisitePlan(
        quest_id=quest_id, parsed_references=parsed,
        unparsed_source_links=missing,
        original_parsed_direct_quest_ids=r.parsed_direct_prerequisites,
        synthetic_parsed_reference_state=parsed_state,
        overall_state=overall_state,
    )


def _parse_args(items: list[str]) -> dict[str, bool | None]:
    result = {}
    for item in items:
        require(type(item) is str and item.count("=") == 1,
                "Expected existing_quest_id=true|false|unknown")
        name, value = item.split("=", 1)
        require(bool(name) and value in ("true", "false", "unknown") and name not in result,
                "Duplicate, unknown or malformed synthetic marker")
        result[name] = {"true": True, "false": False, "unknown": None}[value]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthetic parsed-prerequisite markers; never eligibility")
    parser.add_argument("--quest", help="Preview-only quest ID")
    parser.add_argument("--synthetic-reference", action="append", default=[], metavar="ID=true|false|unknown")
    args = parser.parse_args()
    require(not args.synthetic_reference or args.quest is not None,
            "Synthetic markers require an explicit quest ID")
    if args.quest:
        plan = simulate_parsed_prerequisites(args.quest,
                    synthetic_references=_parse_args(args.synthetic_reference))
        output = asdict(plan)
    else:
        _, _, inventory = verify_source()
        output = asdict(inventory)
    print("STEP 280.533 - PURE SYNTHETIC PARSED-PREREQUISITE REFERENCE MODEL")
    print(json.dumps(output, sort_keys=True, ensure_ascii=False, indent=2))
    print("No completed or started quests observed; missing graph links NOT inserted")
    print("Independent authorisation: NOT GRANTED; live quest resolver unchanged")
    print("STEP 280.533: PASS - SYNTHETIC ONLY")


if __name__ == "__main__":
    main()
