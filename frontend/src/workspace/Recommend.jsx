import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { post } from "../api";
import { Alert, Button, Panel } from "../components/ui";
import { DIRECTION } from "../format";
import { clearDraft, toggle } from "./useDraft";

const MIN_JUSTIFICATION = 30;

function Choices({ name, legend, hint, error, items, isChecked, onChoose, type = "radio" }) {
  return (
    <fieldset id={name} tabIndex={-1} aria-describedby={error ? `${name}-error` : undefined}>
      <legend className="font-display text-lg font-bold">{legend}</legend>
      {hint && <p className="text-sm text-muted">{hint}</p>}
      {error && <p id={`${name}-error`} className="mt-1 font-semibold text-bad">{error}</p>}
      <div className="mt-2">
        {items.map((item) => (
          <label key={item.id} className="flex cursor-pointer items-start gap-3 rounded-md px-2 py-2.5 hover:bg-page">
            <input
              type={type}
              name={name}
              checked={isChecked(item.id)}
              onChange={() => onChoose(item.id)}
              className="mt-0.5 size-5 shrink-0 accent-brand"
            />
            {item.text}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export default function Recommend({ attempt, draft, setDraft }) {
  const { decision, recommendation_choices: choices } = attempt;
  const [errors, setErrors] = useState({});
  const [failure, setFailure] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const summary = useRef(null);

  if (!decision.outcome) {
    return (
      <Panel>
        <h2 className="text-xl">Test a plan first</h2>
        <p className="mt-2 max-w-[60ch]">
          Your recommendation is based on a simulated plan.{" "}
          <Link className="font-semibold text-brand underline underline-offset-4" to={`/attempts/${attempt.id}/decisions`}>
            Go to Decisions
          </Link>{" "}
          and run a simulation.
        </p>
      </Panel>
    );
  }

  const plan = decision.options.filter((o) => decision.selected.includes(o.id));
  const goals = decision.objectives.map((o) => decision.metrics.find((m) => m.key === o.metric));
  const unanswered = attempt.challenges.length - Object.keys(attempt.answers).length;

  function check() {
    const found = {};
    if (!draft.problem_choice) found.problem_choice = "Choose the problem.";
    if (!draft.evidence_ids.length) found.evidence_ids = "Choose at least one item.";
    if (!draft.root_cause_choice) found.root_cause_choice = "Choose the root cause.";
    if (!plan.some((o) => o.id === draft.solution_option_id)) found.solution_option_id = "Choose your lead strategy.";
    if (goals.some((m) => !draft.expected_impact[m.key])) found.expected_impact = "Choose a direction for each one.";
    if (draft.justification.trim().length < MIN_JUSTIFICATION) {
      found.justification = `Write at least ${MIN_JUSTIFICATION} characters.`;
    }
    return found;
  }

  function review() {
    const found = check();
    setErrors(found);
    setFailure(null);
    const first = Object.keys(found)[0];
    if (first) {
      document.getElementById(first)?.focus();
      document.getElementById(first)?.scrollIntoView({ block: "center" });
    } else {
      setConfirming(true);
      requestAnimationFrame(() => summary.current?.focus());
    }
  }

  async function submit() {
    setBusy(true);
    setFailure(null);
    try {
      const impact = Object.fromEntries(goals.map((m) => [m.key, draft.expected_impact[m.key]]));
      await post(`/attempts/${attempt.id}/submit`, { ...draft, expected_impact: impact });
      clearDraft(attempt.id);
      navigate(`/attempts/${attempt.id}/result`, { replace: true });
    } catch (e) {
      setErrors(e.fields ?? {});
      setFailure(e.message);
      setConfirming(false);
      setBusy(false);
    }
  }

  const change = (part) => {
    setDraft(part);
    setErrors((old) => ({ ...old, [Object.keys(part)[0]]: undefined }));
    setConfirming(false);
  };

  return (
    <Panel className="max-w-4xl space-y-8">
      <Choices
        name="problem_choice"
        legend="What is the real problem?"
        items={choices.problem}
        error={errors.problem_choice}
        isChecked={(id) => draft.problem_choice === id}
        onChoose={(id) => change({ problem_choice: id })}
      />
      <Choices
        name="evidence_ids"
        type="checkbox"
        legend="Which evidence supports your case?"
        hint="Items you marked while reading are already ticked. Leave out anything that does not help."
        items={attempt.evidence.map((e) => ({ id: e.id, text: e.title }))}
        error={errors.evidence_ids}
        isChecked={(id) => draft.evidence_ids.includes(id)}
        onChoose={(id) => change({ evidence_ids: toggle(draft.evidence_ids, id) })}
      />
      <Choices
        name="root_cause_choice"
        legend="What is the root cause?"
        items={choices.root_cause}
        error={errors.root_cause_choice}
        isChecked={(id) => draft.root_cause_choice === id}
        onChoose={(id) => change({ root_cause_choice: id })}
      />
      <Choices
        name="solution_option_id"
        legend="Which strategy leads your solution?"
        hint="These are the strategies in your simulated plan. Pick the one that acts most directly on the root cause."
        items={plan.map((o) => ({ id: o.id, text: o.label }))}
        error={errors.solution_option_id}
        isChecked={(id) => draft.solution_option_id === id}
        onChoose={(id) => change({ solution_option_id: id })}
      />
      <fieldset id="expected_impact" tabIndex={-1}>
        <legend className="font-display text-lg font-bold">What impact do you expect?</legend>
        {errors.expected_impact && <p className="mt-1 font-semibold text-bad">{errors.expected_impact}</p>}
        <div className="mt-2 grid gap-4 sm:grid-cols-2">
          {goals.map((m) => (
            <label key={m.key} className="block">
              <span className="mb-1 block font-semibold">{m.label}</span>
              <select
                className="min-h-11 w-full rounded-md border border-field bg-surface px-3"
                value={draft.expected_impact[m.key] ?? ""}
                onChange={(e) => change({ expected_impact: { ...draft.expected_impact, [m.key]: e.target.value } })}
              >
                <option value="" disabled>Choose…</option>
                {Object.entries(DIRECTION).map(([id, text]) => (
                  <option key={id} value={id}>{text}</option>
                ))}
              </select>
            </label>
          ))}
        </div>
      </fieldset>
      <div>
        <label htmlFor="justification" className="font-display text-lg font-bold">Justify your recommendation</label>
        <p id="justification-hint" className="text-sm text-muted">
          Use figures from the case. This text is kept with your result but does not affect the score.
        </p>
        {errors.justification && <p className="mt-1 font-semibold text-bad">{errors.justification}</p>}
        <textarea
          id="justification"
          rows={6}
          maxLength={4000}
          aria-describedby="justification-hint"
          aria-invalid={errors.justification ? true : undefined}
          className="mt-2 w-full rounded-md border border-field px-3 py-2 leading-relaxed aria-invalid:border-2 aria-invalid:border-bad"
          value={draft.justification}
          onChange={(e) => change({ justification: e.target.value })}
        />
      </div>
      {failure && <Alert>{failure}</Alert>}
      {confirming ? (
        <div ref={summary} tabIndex={-1} className="space-y-3 rounded-md border border-brand bg-brand-soft p-4">
          <p className="font-semibold">Submit this case?</p>
          <p>
            {unanswered > 0 && (
              <strong>{unanswered === 1 ? "1 question is" : `${unanswered} questions are`} still unanswered and will score zero. </strong>
            )}
            Your answers, plan and recommendation will be locked and scored. You can try the case again afterwards.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button onClick={submit} busy={busy}>{busy ? "Scoring…" : "Submit for scoring"}</Button>
            <Button look="secondary" onClick={() => setConfirming(false)} disabled={busy}>Keep editing</Button>
          </div>
        </div>
      ) : (
        <Button onClick={review}>Review and submit</Button>
      )}
    </Panel>
  );
}
