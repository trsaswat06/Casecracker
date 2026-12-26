"""Evaluation Engine (FR-09): the 100-mark rubric of SRS section 2.4.4.

evaluate() only reads and returns results. The caller stores everything in one
transaction.
"""

from dataclasses import dataclass

from . import answers, simulator

CRITERIA = {
    "PROBLEM": ("Problem identification", ("PROBLEM",)),
    "INTERPRETATION": ("Data interpretation", ("EVIDENCE", "QUESTIONS")),
    "ACCURACY": ("Analytical accuracy", ("ACCURACY",)),
    "RECOMMENDATION": ("Recommendation quality", ("ROOT_CAUSE", "SOLUTION", "IMPACT")),
    "OUTCOME": ("Decision outcome", ("OUTCOME",)),
}
DEFAULT_WEIGHTS = {"PROBLEM": 15, "EVIDENCE": 10, "QUESTIONS": 15, "ACCURACY": 20,
                   "ROOT_CAUSE": 10, "SOLUTION": 10, "IMPACT": 5, "OUTCOME": 15}


@dataclass
class Criterion:
    code: str
    max_marks: float
    marks: float
    feedback: str


def evidence_share(cited: set[int], key: set[int]) -> float:
    """Share of the key evidence cited. Each irrelevant item costs half a key item."""
    if not key:
        return 1.0
    return max(0.0, (len(cited & key) - 0.5 * len(cited - key)) / len(key))


def question_share(challenges, marks: dict[int, float]) -> tuple[float, int, int]:
    total = sum(c.marks for c in challenges)
    right = sum(1 for c in challenges if marks[c.id] >= c.marks)
    return (sum(marks[c.id] for c in challenges) / total if total else 1.0), right, len(challenges)


def evaluate(case, responses: dict[int, object], recommendation, outcome: dict, load_dataset):
    """Return (five criteria, marks per challenge id)."""
    rubric, weights = case.rubric, case.rubric["weights"]
    marks = {c.id: answers.mark(c, responses.get(c.id), load_dataset) for c in case.challenges}
    objectives = rubric["objectives"]
    metric_labels = {m["key"]: m["label"] for m in case.baseline["metrics"]}

    # Problem identification
    problem_ok = recommendation.problem_choice in rubric["problem"]["accepted"]
    problem_text = ("You identified the business problem correctly." if problem_ok else
                    "The problem you chose is not the one the case turns on. " + rubric["problem"].get("hint", ""))

    # Data interpretation
    key = {e.id for e in case.evidence if e.is_key}
    cited = set(recommendation.evidence_ids)
    evidence = evidence_share(cited, key)
    q_share, q_right, q_total = question_share([c for c in case.challenges if c.category == "INTERPRETATION"], marks)
    interpretation_text = f"You cited {len(cited & key)} of the {len(key)} key evidence items"
    extra = len(cited - key)
    interpretation_text += (f" and {extra} that did not support the case, which cost marks. " if extra else ". ")
    interpretation_text += f"You got {q_right} of {q_total} interpretation questions fully right."

    # Analytical accuracy
    a_share, a_right, a_total = question_share([c for c in case.challenges if c.category == "CALCULATION"], marks)
    accuracy_text = f"You got {a_right} of {a_total} calculations right."
    if a_right < a_total:
        accuracy_text += " Read the method under each wrong answer, then redo it in the Data Lab."

    # Recommendation quality
    cause_ok = recommendation.root_cause_choice in rubric["root_cause"]["accepted"]
    solution_ok = recommendation.solution in rubric["solution"]["accepted"]
    agreed = [o["metric"] for o in objectives
              if recommendation.expected_impact.get(o["metric"])
              == simulator.direction(outcome["baseline"][o["metric"]], outcome["simulated"][o["metric"]])]
    impact = len(agreed) / len(objectives)
    parts = ["Your root cause fits the evidence." if cause_ok else
             "Your root cause does not explain the evidence. " + rubric["root_cause"].get("hint", ""),
             f"Your lead strategy, '{recommendation.solution}', addresses the root cause." if solution_ok else
             f"Your lead strategy, '{recommendation.solution}', does not act on the root cause directly."]
    if impact == 1:
        parts.append("The impact you expected matches your simulation.")
    else:
        wrong = [metric_labels[o["metric"]] for o in objectives if o["metric"] not in agreed]
        parts.append(f"The impact you expected for {', '.join(wrong)} does not match your simulation.")

    # Decision outcome
    reached = simulator.weighted_attainment(objectives, outcome)
    short = [metric_labels[o["metric"]] for o in objectives if simulator.attainment(
        outcome["baseline"][o["metric"]], outcome["simulated"][o["metric"]], o["target"]) < 0.995]
    outcome_text = f"Your plan reached {reached:.0%} of the way to the case targets."
    outcome_text += f" Still short of target: {', '.join(short)}." if short else " Every target was met."

    def criterion(code, feedback, **shares):
        parts = CRITERIA[code][1]
        most = sum(weights[p] for p in parts)
        got = sum(weights[p] * shares[p] for p in parts)
        return Criterion(code, most, round(min(most, got), 2), " ".join(feedback.split()))

    return [
        criterion("PROBLEM", problem_text, PROBLEM=problem_ok),
        criterion("INTERPRETATION", interpretation_text, EVIDENCE=evidence, QUESTIONS=q_share),
        criterion("ACCURACY", accuracy_text, ACCURACY=a_share),
        criterion("RECOMMENDATION", " ".join(parts), ROOT_CAUSE=cause_ok, SOLUTION=solution_ok, IMPACT=impact),
        criterion("OUTCOME", outcome_text, OUTCOME=reached),
    ], marks
