import { useState } from "react";

import { post } from "../api";
import Outcome from "../components/Outcome";
import { Alert, Button, Panel } from "../components/ui";
import { number } from "../format";

export default function Decisions({ attempt, onSimulated, onContinue }) {
  const { options, budget, metrics, objectives, outcome, selected } = attempt.decision;
  const [chosen, setChosen] = useState(selected);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const groups = Object.entries(Object.groupBy(options, (o) => o.group));
  const spent = options.filter((o) => chosen.includes(o.id)).reduce((sum, o) => sum + o.cost, 0);
  const over = budget !== null && spent > budget;
  const changed = [...chosen].sort().join() !== [...selected].sort().join();

  function choose(group, id) {
    const others = group.map((o) => o.id);
    setChosen((old) => [...old.filter((x) => !others.includes(x)), ...(id ? [id] : [])]);
    setError(null);
  }

  async function run() {
    setBusy(true);
    setError(null);
    try {
      onSimulated(await post(`/attempts/${attempt.id}/simulate`, { option_ids: chosen }));
    } catch (e) {
      setError(e.message);
    }
    setBusy(false);
  }

  const goals = objectives.map((o) => {
    const m = metrics.find((x) => x.key === o.metric);
    return `${m.label.toLowerCase()} from ${number(m.value, m.unit)} to ${number(o.target, m.unit)}`;
  });

  return (
    <div className="grid gap-5 xl:grid-cols-2">
      <div className="space-y-4">
        <p className="max-w-[68ch]">
          Move {goals.join(", and ")}. Choose at most one strategy from each group, then run the simulation as often as
          you like.
        </p>
        {groups.map(([name, group]) => (
          <Panel key={name} className="!p-4">
            <fieldset>
              <legend className="mb-1 font-display text-lg font-bold">{name}</legend>
              {group.map((o) => (
                <label key={o.id} className="flex cursor-pointer items-start gap-3 rounded-md px-2 py-2.5 hover:bg-page">
                  <input
                    type="radio"
                    name={`group-${name}`}
                    checked={chosen.includes(o.id)}
                    onChange={() => choose(group, o.id)}
                    className="mt-0.5 size-5 shrink-0 accent-brand"
                  />
                  <span className="flex-1">
                    <span className="font-semibold">{o.label}</span>
                    <span className="block text-sm text-muted">{o.description}</span>
                  </span>
                  <span className="font-semibold tabular-nums">{o.cost ? number(o.cost, "₹") : "Free"}</span>
                </label>
              ))}
              <label className="flex cursor-pointer items-center gap-3 rounded-md px-2 py-2.5 hover:bg-page">
                <input
                  type="radio"
                  name={`group-${name}`}
                  checked={!group.some((o) => chosen.includes(o.id))}
                  onChange={() => choose(group, null)}
                  className="size-5 shrink-0 accent-brand"
                />
                <span className="text-muted">No change</span>
              </label>
            </fieldset>
          </Panel>
        ))}
      </div>
      <div className="space-y-4 xl:sticky xl:top-4 xl:self-start">
        <Panel className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p>
              Plan cost <strong className="tabular-nums">{number(spent, "₹")}</strong>
              {budget !== null && <> of {number(budget, "₹")}</>}
              {over && <span className="block font-semibold text-bad">Over budget by {number(spent - budget, "₹")}</span>}
            </p>
            <Button onClick={run} busy={busy} disabled={!chosen.length}>
              {busy ? "Running…" : "Run simulation"}
            </Button>
          </div>
          {error && (
            <Alert>
              {error}
              {outcome && " Your last result is unchanged."}
            </Alert>
          )}
        </Panel>
        <Panel className="space-y-5">
          <div aria-live="polite">
            <h2 className="text-xl">Simulated result</h2>
            {outcome ? (
              <p className="mt-1 text-sm text-muted">
                {changed
                  ? "This result is for your last simulated plan. Run it again to see your changes."
                  : `Plan: ${outcome.options.join("; ")}.`}
              </p>
            ) : (
              <p className="mt-1 text-muted">Choose your strategies and run the simulation to compare before and after.</p>
            )}
          </div>
          {outcome && (
            <>
              <Outcome metrics={metrics} objectives={objectives} outcome={outcome} />
              <p className="text-sm text-muted">Results follow fixed teaching rules. They are not real business forecasts.</p>
              <Button look="secondary" onClick={onContinue} disabled={changed}>
                Use this plan in my recommendation
              </Button>
            </>
          )}
        </Panel>
      </div>
    </div>
  );
}
