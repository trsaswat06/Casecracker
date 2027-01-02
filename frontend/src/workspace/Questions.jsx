import { useState } from "react";

import { del, put } from "../api";
import { Button, inputClass, Panel } from "../components/ui";
import PartnerReview from "./PartnerReview";

/** "1,23,456.5", "₹200" and "12%" are all fine to type. Returns null when it is not a number. */
export function parseNumber(text) {
  const plain = text.replace(/[,\s₹%]/g, "").replace("−", "-");
  return /^-?(\d+\.?\d*|\.\d+)$/.test(plain) ? Number(plain) : null;
}

function Question({ index, item, attemptId, value, onSaved, onOpenData, datasetName }) {
  const [text, setText] = useState(value === undefined ? "" : String(value));
  const [pending, setPending] = useState(undefined); // a choice shown while it is being saved
  const [state, setState] = useState(value === undefined ? "" : "saved"); // "" | saving | saved | error text
  const failed = !["", "saving", "saved"].includes(state);
  const shown = pending === undefined ? value : pending;

  async function save(next) {
    setPending(next);
    setState("saving");
    try {
      if (next === null) await del(`/attempts/${attemptId}/answers/${item.id}`);
      else await put(`/attempts/${attemptId}/answers`, { challenge_id: item.id, value: next });
      onSaved(item.id, next);
      setState(next === null ? "" : "saved");
    } catch (error) {
      setState(`Not saved. ${error.message}`);
    }
    setPending(undefined);
  }

  function saveNumber() {
    if (!text.trim()) return value === undefined ? setState("") : save(null);
    const next = parseNumber(text);
    if (next === null) return setState("Enter a number, such as 1250 or 12.5.");
    if (next !== value || failed) save(next);
    else setState("saved");
  }

  const numeric = item.type === "NUMERIC";
  const many = item.type === "MULTI_SELECT";
  const statusId = `status-${item.id}`;

  return (
    <Panel>
      <fieldset aria-describedby={statusId}>
        <legend className="max-w-[68ch] font-semibold">
          {index}. {item.prompt}
        </legend>
        <p className="mt-1 text-sm text-muted">
          {item.category === "CALCULATION" ? "Calculation" : "Interpretation"}, {item.marks} marks
        </p>
        <div className="mt-4">
          {numeric ? (
            <div className="flex max-w-xs items-center gap-2">
              {item.unit === "₹" && <span className="font-semibold">₹</span>}
              <input
                inputMode="decimal"
                autoComplete="off"
                aria-label={`Answer to question ${index}${item.unit ? `, in ${item.unit}` : ""}`}
                aria-invalid={failed || undefined}
                className={inputClass}
                value={text}
                onChange={(e) => {
                  setText(e.target.value);
                  setState("");
                }}
                onBlur={saveNumber}
                onKeyDown={(e) => e.key === "Enter" && saveNumber()}
              />
              {item.unit && item.unit !== "₹" && <span className="font-semibold">{item.unit}</span>}
            </div>
          ) : (
            <div className="max-w-[68ch] space-y-1">
              {item.choices.map((c) => {
                const checked = many ? (shown || []).includes(c.id) : shown === c.id;
                return (
                  <label key={c.id} className="flex cursor-pointer items-start gap-3 rounded-md px-2 py-2.5 hover:bg-page">
                    <input
                      type={many ? "checkbox" : "radio"}
                      name={`question-${item.id}`}
                      checked={checked}
                      disabled={state === "saving" && many}
                      className="mt-0.5 size-5 shrink-0 accent-brand"
                      onChange={() => {
                        if (!many) return save(c.id);
                        const next = checked ? shown.filter((x) => x !== c.id) : [...(shown || []), c.id];
                        save(next.length ? next : null);
                      }}
                    />
                    {c.text}
                  </label>
                );
              })}
            </div>
          )}
        </div>
      </fieldset>
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1">
        <p id={statusId} role="status" className={`text-sm ${failed ? "font-semibold text-bad" : "text-muted"}`}>
          {{ "": "Not answered", saving: "Saving…", saved: "Saved" }[state] ?? state}
        </p>
        {datasetName && (
          <Button look="quiet" className="text-sm" onClick={() => onOpenData(item.dataset_id)}>
            Open {datasetName} in the Data Lab
          </Button>
        )}
      </div>
    </Panel>
  );
}

export default function Questions({ attempt, onSaved, onOpenData, onReviewed }) {
  const names = Object.fromEntries(attempt.datasets.map((d) => [d.id, d.name]));
  return (
    <div className="space-y-4">
      <p className="max-w-[68ch] text-muted">
        Answers save as you go and stay editable until you submit the case. Numbers within 1% of the exact value count as
        right, so round as you like.
      </p>
      {attempt.challenges.map((item, i) => (
        <Question
          key={item.id}
          index={i + 1}
          item={item}
          attemptId={attempt.id}
          value={attempt.answers[item.id]}
          datasetName={names[item.dataset_id]}
          onSaved={onSaved}
          onOpenData={onOpenData}
        />
      ))}
      <PartnerReview attempt={attempt} onReviewed={onReviewed} />
    </div>
  );
}
