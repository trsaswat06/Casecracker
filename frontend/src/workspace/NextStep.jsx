import { Button } from "../components/ui";

/** Works out the act the player is in and the most useful thing to do next. */
export function nextStep(attempt, draft) {
  const left = attempt.challenges.length - Object.keys(attempt.answers).length;
  const { review } = attempt;
  if (!draft.evidence_ids.length) {
    return { act: 1, name: "Investigate", step: "evidence", go: "Open the evidence", text: "Read the evidence and mark the items that explain the problem." };
  }
  if (left === attempt.challenges.length) {
    return { act: 1, name: "Investigate", step: "questions", go: "See the questions", text: "See what you have to prove, then find the figures in the Data Lab." };
  }
  if (left > 0) {
    return { act: 2, name: "Prove", step: "questions", go: "Go to the questions", text: `${left === 1 ? "1 question is" : `${left} questions are`} still open. The Data Lab has the figures.` };
  }
  if (!attempt.decision.outcome) {
    return review.used
      ? { act: 3, name: "Decide", step: "decisions", go: "Plan the fix", text: "Choose strategies within the budget and run the simulation." }
      : { act: 2, name: "Prove", step: "questions", go: "Ask for a review", text: "Every question is answered. Have the partner review them, or move on to your decisions." };
  }
  return { act: 3, name: "Decide", step: "recommend", go: "Write it", text: "Improve your plan as often as you like, then write your recommendation." };
}

export default function NextStep({ attempt, draft, step, go }) {
  const next = nextStep(attempt, draft);
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-lg bg-brand-dark px-4 py-3 text-white">
      <p className="whitespace-nowrap">
        <span className="text-sm text-brand-soft">Act {next.act} of 4</span>{" "}
        <strong className="font-display text-lg">{next.name}</strong>
      </p>
      <p className="min-w-56 flex-1">{next.text}</p>
      {step !== next.step && (
        <Button look="secondary" className="border-transparent" onClick={() => go(next.step)}>
          {next.go}
        </Button>
      )}
    </div>
  );
}
