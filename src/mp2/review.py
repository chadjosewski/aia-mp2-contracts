"""Evaluation step 3: the human spot check of the failure labels, from the command line.

A fixed sample of 10 labeled pairs (2 per fit level, with flagged implausible or vague
pairs included where they exist) is shown one at a time: the terms sheet, the
agreement and, for each of the six flags, what the labeler decided and why. The reviewer
answers agree or disagree per flag. Every finished pair is saved at once, so a session
can stop anywhere and pick up later. The reviewer sees the system's labels: this checks
that the rules compute what they claim, which is what the course's spot check asks.
Labels made with an LLM as verifier are recorded as LLM-assisted.
"""

from __future__ import annotations

import random
import textwrap
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mp2.label_stage import latest
from mp2.labels import FLAGS
from mp2.runs import append_jsonl, read_json, read_jsonl, utc_stamp, write_json

SPOT_FILE = "spot_check_human.jsonl"
SAMPLE_FILE = "spot_check_sample.json"
FIT_ORDER = ["excellent", "good", "partial", "poor", "mismatch"]
FLAG_QUESTIONS = {
    "low_overlap": "Does the agreement cover less than 40 % of the asked clauses (Jaccard)?",
    "insurance_shortfall": "Is its professional liability limit under half the required minimum?",
    "risk_mismatch": "Is its risk level more than one level from the owner's?",
    "missing_core_clauses": "Is any of the owner's first three required clauses missing?",
    "implausible_commitment": "Does it make a commitment a consultant could not credibly make "
                              "or insure, or contain an impossible date?",
    "vague_language": "Is it drafted in vague, boilerplate-heavy or repetitive language?",
}


BASE_SEED = 20261209


def round_files(round_no: int = 1) -> tuple[str, str]:
    """(sample file, human file) for a spot-check round. Round 1 keeps the original names."""
    if round_no == 1:
        return SAMPLE_FILE, SPOT_FILE
    return (f"spot_check_sample_r{round_no}.json", f"spot_check_human_r{round_no}.jsonl")


def earlier_pairs(run_dir: Path, round_no: int) -> set[str]:
    """Pair ids sampled in rounds before this one, so a new round is independent of them."""
    seen: set[str] = set()
    for r in range(1, round_no):
        path = run_dir / round_files(r)[0]
        if path.exists():
            seen.update(read_json(path)["pair_ids"])
    return seen


def select_sample(labels: list[dict[str, Any]], seed: int = BASE_SEED,
                  exclude: set[str] | frozenset[str] = frozenset()) -> list[str]:
    """2 pairs per fit level: one with an implausible or vague flag if any, one at random."""
    rng = random.Random(f"spot:{seed}")
    chosen: list[str] = []
    for fit in FIT_ORDER:
        pool = [lab for lab in labels
                if lab["fit_level"] == fit and lab["pair_id"] not in exclude]
        if not pool:
            continue
        rng.shuffle(pool)
        flagged = [lab for lab in pool if lab["flags"]["implausible_commitment"]
                   or lab["flags"]["vague_language"]]
        first = flagged[0] if flagged else pool[0]
        others = [lab for lab in pool if lab is not first]
        other_style = [lab for lab in others if lab["drafting_style"] != first["drafting_style"]]
        chosen.append(first["pair_id"])
        if others:
            chosen.append((other_style or others)[0]["pair_id"])
    return chosen


def _wrap(text: str, indent: str = "    ") -> str:
    return textwrap.fill(str(text), 96, initial_indent=indent, subsequent_indent=indent)


def render_pair(sheet: dict[str, Any], agreement: dict[str, Any], label: dict[str, Any]) -> str:
    req = sheet["requirements"]
    lines = [
        "=" * 100,
        (f"PAIR {label['pair_id']}   planned fit: {label['fit_level']}   style: "
         f"{label['drafting_style']}   niche: {label['is_niche_project']}"),
        "-" * 100,
        f"TERMS SHEET  {sheet['project_title']}  ({sheet['owner']['name']})",
        f"  Required (first 3 are core): {'; '.join(req['required_clauses'])}",
        f"  Preferred: {'; '.join(req['preferred_clauses']) or 'none'}",
        (f"  Professional liability minimum: {req['professional_liability_min_usd']:,} USD   "
         f"risk level: {req['risk_level']}   period: {req['performance_period_months']} months"),
        "-" * 100,
        f"AGREEMENT  {agreement['title']}",
        (f"  Professional liability: {agreement['insurance']['professional_liability_usd']:,} "
         f"USD   risk level: {agreement['risk_level']}   liability cap: "
         f"{agreement.get('liability_cap_usd') or 'uncapped'}"),
        (f"  Schedule: {agreement['schedule']['commencement_date']} to "
         f"{agreement['schedule'].get('completion_date')}"),
        "  Licences: " + "; ".join(
            f"{x['credential']} ({x['issued_date']} to {x.get('expires_date') or 'no expiry'})"
            for x in agreement["licensure"]),
        "  Summary:",
        _wrap(agreement["summary"]),
        "  Clauses:",
    ]
    for c in agreement["clauses"]:
        lines.append(f"   * {c['heading']}  [{c['obligation']}]")
        lines.append(_wrap(c["text"], "       "))
    return "\n".join(lines)


def render_flag(flag: str, label: dict[str, Any]) -> str:
    e = label["evidence"]
    detail = {
        "low_overlap": f"overlap {label['clause_overlap']:.2f}; asked {e['asked_clauses']}; "
                       f"agreement {e['agreement_clauses']}",
        "insurance_shortfall": f"ratio to minimum {label['insurance_ratio']:.2f}",
        "risk_mismatch": f"gap {label['risk_gap']} level(s)",
        "missing_core_clauses": f"missing {e['missing_core'] or 'none'}",
        "implausible_commitment": f"absolute clauses {e['absolute_clauses']}; phrases "
                                  f"{e['guarantee_phrases']}; timeline {e['timeline']}",
        "vague_language": f"phrases {e['vague_phrases']}; repeated words {e['repeated_words']}",
    }[flag]
    said = "YES" if label["flags"][flag] else "no"
    return f"\n{flag}: system says {said}\n  {FLAG_QUESTIONS[flag]}\n  evidence: {detail}"


def run_review(
    run_dir: Path, ask: Callable[[str], str] = input, say: Callable[[str], None] = print,
    llm_assisted: bool | None = None, round_no: int = 1,
) -> Path:
    labels = {lab["pair_id"]: lab for lab in read_jsonl(latest(run_dir, "failure_labels"))}
    validated = read_json(latest(run_dir, "validated_data"))
    sheets = {r["metadata"]["trace_id"]: r for r in validated["terms_sheet"]}
    agreements = {r["metadata"]["trace_id"]: r for r in validated["agreement"]}

    sample_name, human_name = round_files(round_no)
    sample_path = run_dir / sample_name
    if sample_path.exists():
        sample = read_json(sample_path)["pair_ids"]
    else:
        sample = prepare_sample(run_dir, round_no)
    out = run_dir / human_name
    done = {r["pair_id"] for r in read_jsonl(out)}
    if llm_assisted is None:
        llm_assisted = ask("Are these labels made with an LLM as verifier? [y/n] ").strip()\
            .lower().startswith("y")
    for n, pair_id in enumerate(sample, 1):
        if pair_id in done:
            continue
        lab = labels[pair_id]
        say(f"\n[{n}/{len(sample)}]")
        say(render_pair(sheets[lab["terms_sheet_trace_id"]],
                        agreements[lab["agreement_trace_id"]], lab))
        answers: dict[str, bool] = {}
        notes: dict[str, str] = {}
        for flag in FLAGS:
            say(render_flag(flag, lab))
            while True:
                reply = ask("  agree? [a]gree / [d]isagree / [q]uit: ").strip().lower()
                if reply in {"a", "d", "q"}:
                    break
            if reply == "q":
                say("Stopped. Finished pairs are saved.")
                return out
            answers[flag] = reply == "a"
            if reply == "d":
                notes[flag] = ask("  why (one line): ").strip()
        append_jsonl(out, {
            "pair_id": pair_id, "fit_level": lab["fit_level"],
            "system_flags": lab["flags"], "reviewer_agrees": answers,
            "pair_agrees": all(answers.values()), "notes": notes,
            "llm_assisted": llm_assisted, "labeled_at": utc_stamp(),
        })
    suffix = f" --round {round_no}" if round_no != 1 else ""
    say(f"\nAll {len(sample)} pairs reviewed. Summary: "
        f"uv run mp2 review-summary {run_dir.name}{suffix}")
    return out


def prepare_sample(run_dir: Path, round_no: int = 1) -> list[str]:
    """Draw and save a round's sample (new seed per round, earlier rounds' pairs excluded)."""
    labels_file = latest(run_dir, "failure_labels")
    labels = read_jsonl(labels_file)
    sample = select_sample(labels, seed=BASE_SEED + round_no - 1,
                           exclude=earlier_pairs(run_dir, round_no))
    write_json(run_dir / round_files(round_no)[0],
               {"pair_ids": sample, "created": utc_stamp(), "round": round_no,
                "labels_file": labels_file.name})
    return sample


def summarise(run_dir: Path, round_no: int = 1) -> dict[str, Any]:
    rows = read_jsonl(run_dir / round_files(round_no)[1])
    per_flag = {f: round(sum(r["reviewer_agrees"][f] for r in rows) / len(rows), 3)
                for f in FLAGS} if rows else {}
    return {
        "pairs_reviewed": len(rows),
        "pair_agreement": round(sum(r["pair_agrees"] for r in rows) / len(rows), 3)
        if rows else None,
        "target": 0.8,
        "flag_agreement": per_flag,
        "llm_assisted": sorted({r["llm_assisted"] for r in rows}),
        "disagreements": [{"pair_id": r["pair_id"], **r["notes"]} for r in rows if r["notes"]],
    }
