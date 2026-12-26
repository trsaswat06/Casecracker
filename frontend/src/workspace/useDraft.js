import { useCallback, useState } from "react";

const EMPTY = {
  problem_choice: "",
  evidence_ids: [],
  root_cause_choice: "",
  solution_option_id: null,
  expected_impact: {},
  justification: "",
};

const key = (attemptId) => `casecracker-draft-${attemptId}`;

export function clearDraft(attemptId) {
  try {
    localStorage.removeItem(key(attemptId));
  } catch {
    // Storage can be blocked. The draft then lasts until the page is closed.
  }
}

/** The unfinished recommendation, kept in this browser so a refresh does not lose it. */
export function useDraft(attemptId) {
  const [draft, setState] = useState(() => {
    try {
      return { ...EMPTY, ...JSON.parse(localStorage.getItem(key(attemptId))) };
    } catch {
      return EMPTY;
    }
  });
  const setDraft = useCallback(
    (change) =>
      setState((old) => {
        const next = { ...old, ...change };
        try {
          localStorage.setItem(key(attemptId), JSON.stringify(next));
        } catch {
          // See clearDraft.
        }
        return next;
      }),
    [attemptId],
  );
  return [draft, setDraft];
}

export const toggle = (list, item) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);
