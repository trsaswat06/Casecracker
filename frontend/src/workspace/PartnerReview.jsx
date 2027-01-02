import { useState } from "react";

import { post } from "../api";
import { Alert, Button, Panel } from "../components/ui";

export default function PartnerReview({ attempt, onReviewed }) {
  const { review } = attempt;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const open = attempt.challenges.length - Object.keys(attempt.answers).length;
  const left = review.limit - review.used;

  async function ask() {
    setBusy(true);
    setError(null);
    try {
      onReviewed(await post(`/attempts/${attempt.id}/review`));
    } catch (e) {
      setError(e.message);
    }
    setBusy(false);
  }

  return (
    <Panel className="space-y-3">
      <h2 className="text-xl">Partner review</h2>
      <p className="max-w-[68ch]">
        A senior partner can look over all your answers and tell you how many need another look, but not which ones. You
        can ask {review.limit === 2 ? "twice" : `${review.limit} times`} in each attempt.
      </p>
      <div aria-live="polite">
        {review.used > 0 && (
          <p className="max-w-[68ch] font-semibold">
            {review.open === 0
              ? "“I checked every answer and they all hold up. Go and plan the fix.”"
              : `“${review.open === 1 ? "One answer does" : `${review.open} answers do`} not hold up. Check your filters, and check what you divided by.”`}
          </p>
        )}
      </div>
      {error && <Alert>{error}</Alert>}
      {left > 0 && review.open !== 0 && (
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={ask} busy={busy} disabled={open > 0}>
            {busy ? "Reviewing…" : review.used ? "Ask again" : "Ask for a review"}
          </Button>
          <span className="text-sm text-muted">
            {open > 0
              ? `Answer every question first. ${open} ${open === 1 ? "is" : "are"} still open.`
              : `${left} ${left === 1 ? "review" : "reviews"} left.`}
          </span>
        </div>
      )}
      {left === 0 && review.open > 0 && <p className="text-sm text-muted">You have used both reviews. You can still change your answers.</p>}
    </Panel>
  );
}
