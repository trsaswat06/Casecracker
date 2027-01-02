import { useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";

import { ApiError, get, post } from "../api";
import { ClientMessage, LevelBar, Stamp } from "../components/Game";
import Outcome from "../components/Outcome";
import { Alert, Await, Button, Panel } from "../components/ui";
import { day, DIRECTION, number } from "../format";
import { useLoad } from "../useLoad";

const one = (value) => number(Math.round(value * 10) / 10);

function Criterion({ item }) {
  return (
    <li className="grid gap-x-6 gap-y-1 border-t border-line py-4 md:grid-cols-[15rem_1fr]">
      <div>
        <div className="flex items-baseline justify-between gap-3">
          <h3 className="font-semibold">{item.name}</h3>
          <span className="whitespace-nowrap tabular-nums">
            <strong>{one(item.marks)}</strong> / {item.max_marks}
          </span>
        </div>
        <div className="mt-2 h-2 rounded bg-line">
          <div className="h-full rounded bg-series-1" style={{ width: `${(item.marks / item.max_marks) * 100}%` }} />
        </div>
      </div>
      <p className="max-w-[68ch]">{item.feedback}</p>
    </li>
  );
}

function QuestionReview({ item, index }) {
  const verdict = !item.answered ? "Not answered" : item.awarded >= item.marks ? "Right" : item.awarded > 0 ? "Partly right" : "Wrong";
  const right = verdict === "Right";
  return (
    <li className="border-t border-line py-4">
      <div className="flex items-baseline justify-between gap-4">
        <p className="max-w-[68ch]">{index}. {item.prompt}</p>
        <p className={`shrink-0 text-right text-sm font-semibold ${right ? "text-good" : "text-bad"}`}>
          {verdict}
          <span className="block font-normal text-ink">{one(item.awarded)} / {item.marks}</span>
        </p>
      </div>
      {!right && <p className="mt-2 max-w-[68ch] text-muted">How to work it out: {item.explanation}</p>}
    </li>
  );
}

function Report({ result }) {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const { recommendation: rec } = result;

  async function again() {
    setBusy(true);
    try {
      const { attempt_id } = await post(`/cases/${result.case.id}/attempts`);
      navigate(`/attempts/${attempt_id}`);
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  const progress = useLoad(() => get("/progress"), []);
  const solved = result.ending?.mood === "good";

  return (
    <div className="space-y-6">
      <Panel className="flex flex-wrap items-center gap-x-10 gap-y-4">
        <p className="font-display leading-none font-extrabold tracking-tight">
          <span className="text-7xl">{one(result.final_score)}</span>
          <span className="text-2xl text-muted"> / 100</span>
        </p>
        <div className="flex-1">
          <h1 className="text-2xl">
            {result.case.title} {solved && <Stamp className="ml-2 align-middle">Solved</Stamp>}
          </h1>
          <p className="text-muted">{result.case.domain}, submitted {day(result.submitted_at)}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button look="secondary" onClick={again} busy={busy}>Try this case again</Button>
          <Link to="/cases" className="font-semibold text-brand underline underline-offset-4">Back to cases</Link>
        </div>
        {error && <Alert>{error}</Alert>}
      </Panel>
      {result.ending && (
        <ClientMessage client={result.ending.client} role={result.ending.client_role}>{result.ending.text}</ClientMessage>
      )}
      <Panel className="grid gap-x-10 gap-y-6 md:grid-cols-2">
        <div>
          <p className="mb-3">
            <strong className="font-display text-3xl">+{result.xp_awarded} XP</strong>
            {result.xp_awarded === 0 && (
              <span className="block text-sm text-muted">A repeat attempt earns XP only when it beats your best score.</span>
            )}
          </p>
          {progress.data && <LevelBar progress={progress.data} />}
        </div>
        <div>
          <h2 className="text-lg">{result.new_badges.length ? "New badges" : "No new badge this time"}</h2>
          <ul className="mt-2 space-y-2">
            {result.new_badges.map((b) => (
              <li key={b.code}>
                <strong>{b.name}</strong>. {b.description}
              </li>
            ))}
          </ul>
        </div>
      </Panel>
      <Panel>
        <h2 className="mb-3 text-xl">Score and feedback</h2>
        <ul>{result.breakdown.map((b) => <Criterion key={b.criterion} item={b} />)}</ul>
      </Panel>
      <Panel>
        <h2 className="mb-1 text-xl">Your plan</h2>
        <p className="mb-5 text-muted">{result.outcome.options.join("; ")}. Cost {number(result.outcome.cost, "₹")}.</p>
        <Outcome metrics={result.metrics} objectives={result.objectives} outcome={result.outcome} />
      </Panel>
      <Panel>
        <h2 className="mb-3 text-xl">Questions</h2>
        <ol>{result.questions.map((q, i) => <QuestionReview key={q.id} item={q} index={i + 1} />)}</ol>
      </Panel>
      <Panel>
        <h2 className="mb-3 text-xl">Your recommendation</h2>
        <dl className="max-w-[68ch] space-y-3 [&_dt]:font-semibold">
          <div><dt>Problem</dt><dd>{rec.problem}</dd></div>
          <div><dt>Evidence</dt><dd>{rec.evidence.join("; ")}</dd></div>
          <div><dt>Root cause</dt><dd>{rec.root_cause}</dd></div>
          <div><dt>Lead strategy</dt><dd>{rec.solution}</dd></div>
          <div>
            <dt>Expected impact</dt>
            <dd>
              {result.metrics.filter((m) => rec.expected_impact[m.key])
                .map((m) => `${m.label}: ${DIRECTION[rec.expected_impact[m.key]].toLowerCase()}`).join("; ")}
            </dd>
          </div>
          <div><dt>Justification</dt><dd className="whitespace-pre-line">{rec.justification}</dd></div>
        </dl>
      </Panel>
    </div>
  );
}

export default function Result() {
  const { attemptId } = useParams();
  const result = useLoad(() => get(`/attempts/${attemptId}/result`), [attemptId]);
  if (result.error instanceof ApiError && result.error.status === 409) {
    return <Navigate to={`/attempts/${attemptId}`} replace />;
  }
  return (
    <Await load={result} what="Loading your result">
      {(data) =>
        data.status === "EVALUATED" ? (
          <Report result={data} />
        ) : (
          <Alert action={<Button onClick={result.reload}>Check again</Button>}>
            Your submission is saved, but it could not be scored yet.
          </Alert>
        )
      }
    </Await>
  );
}
