import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";

import { get } from "../api";
import { ClientMessage } from "../components/Game";
import { Await, CaseText, Difficulty, Panel } from "../components/ui";
import { useLoad } from "../useLoad";
import DataLab from "../workspace/DataLab";
import Decisions from "../workspace/Decisions";
import Evidence from "../workspace/Evidence";
import NextStep from "../workspace/NextStep";
import Questions from "../workspace/Questions";
import Recommend from "../workspace/Recommend";
import { useDraft } from "../workspace/useDraft";

const STEPS = [
  { id: "brief", label: "Brief" },
  { id: "evidence", label: "Evidence" },
  { id: "data", label: "Data Lab" },
  { id: "questions", label: "Questions" },
  { id: "decisions", label: "Decisions" },
  { id: "recommend", label: "Recommend" },
];

function Steps({ attemptId, step, notes }) {
  const current = useRef(null);
  // On a phone the steps scroll sideways, so bring the current one into view.
  useEffect(() => {
    current.current?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [step]);
  return (
    <nav aria-label="Case steps" className="-mx-4 overflow-x-auto px-4">
      <ol className="flex min-w-max gap-1 border-b border-line">
        {STEPS.map(({ id, label }) => (
          <li key={id} ref={id === step ? current : undefined}>
            <Link
              to={`/attempts/${attemptId}/${id}`}
              aria-current={id === step ? "step" : undefined}
              className="-mb-px flex min-h-11 items-center gap-2 rounded-t-lg border border-transparent px-4 font-semibold text-muted hover:text-ink aria-[current=step]:border-line aria-[current=step]:border-b-surface aria-[current=step]:bg-surface aria-[current=step]:text-ink"
            >
              {label}
              {notes[id] && <span className="text-sm font-normal">{notes[id]}</span>}
            </Link>
          </li>
        ))}
      </ol>
    </nav>
  );
}

function Open({ attempt, step, setAttempt }) {
  const navigate = useNavigate();
  const [draft, setDraft] = useDraft(attempt.id);
  // The Data Lab stays mounted once opened, so filters and charts survive a look at the evidence.
  const [labOpened, setLabOpened] = useState(step === "data");
  const [labDataset, setLabDataset] = useState(attempt.datasets[0]?.id);
  if (step === "data" && !labOpened) setLabOpened(true);

  const { case: brief } = attempt;
  const answered = Object.keys(attempt.answers).length;
  const go = (id) => navigate(`/attempts/${attempt.id}/${id}`);

  useEffect(() => {
    document.title = `${brief.title} · CaseCracker`;
    return () => {
      document.title = "CaseCracker";
    };
  }, [brief.title]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h1 className="text-2xl sm:text-3xl">{brief.title}</h1>
        <span className="text-muted">{brief.domain}</span>
        <Difficulty level={brief.difficulty} />
      </div>
      <Steps
        attemptId={attempt.id}
        step={step}
        notes={{
          evidence: draft.evidence_ids.length ? `${draft.evidence_ids.length} marked` : "",
          questions: `${answered}/${attempt.challenges.length}`,
          decisions: attempt.decision.outcome ? "simulated" : "",
        }}
      />
      <NextStep attempt={attempt} draft={draft} step={step} go={go} />
      {step === "brief" && (
        <Panel className="space-y-6">
          {brief.story.opening && (
            <ClientMessage client={brief.story.client} role={brief.story.client_role}>
              {brief.story.opening}
            </ClientMessage>
          )}
          <div>
            <h2 className="mb-2 text-xl">The situation</h2>
            <CaseText text={brief.scenario} />
          </div>
          <div>
            <h2 className="mb-2 text-xl">The problem</h2>
            <p className="max-w-[60ch] text-lg leading-relaxed font-semibold">{brief.problem_statement}</p>
          </div>
          <div className="max-w-[68ch]">
            <h2 className="mb-2 text-xl">Your job</h2>
            <p className="leading-relaxed">
              You are the junior consultant on this case. Read the{" "}
              <Link className="font-semibold text-brand underline underline-offset-4" to={`/attempts/${attempt.id}/evidence`}>
                evidence
              </Link>{" "}
              and explore the figures in the Data Lab. Answer the questions, test a plan in Decisions, then submit your
              recommendation. You can move between the steps in any order. Everything locks when you submit.
            </p>
          </div>
        </Panel>
      )}
      {step === "evidence" && <Evidence items={attempt.evidence} draft={draft} setDraft={setDraft} />}
      {labOpened && (
        <div hidden={step !== "data"}>
          <DataLab attemptId={attempt.id} datasets={attempt.datasets} selected={labDataset} onSelect={setLabDataset} />
        </div>
      )}
      {step === "questions" && (
        <Questions
          attempt={attempt}
          onSaved={(id, value) =>
            setAttempt((a) => {
              const answers = { ...a.answers, [id]: value };
              if (value === null) delete answers[id];
              return { ...a, answers };
            })
          }
          onReviewed={(review) => setAttempt((a) => ({ ...a, review }))}
          onOpenData={(id) => {
            setLabDataset(id);
            go("data");
          }}
        />
      )}
      {step === "decisions" && (
        <Decisions
          attempt={attempt}
          onSimulated={(result) => setAttempt((a) => ({ ...a, decision: { ...a.decision, ...result } }))}
          onContinue={() => go("recommend")}
        />
      )}
      {step === "recommend" && <Recommend attempt={attempt} draft={draft} setDraft={setDraft} />}
    </div>
  );
}

export default function Workspace() {
  const { attemptId, step = "brief" } = useParams();
  const attempt = useLoad(() => get(`/attempts/${attemptId}`), [attemptId]);
  if (!STEPS.some((s) => s.id === step)) return <Navigate to={`/attempts/${attemptId}`} replace />;
  return (
    <Await load={attempt} what="Opening the case file">
      {(data) =>
        data.status === "IN_PROGRESS" ? (
          <Open key={data.id} attempt={data} step={step} setAttempt={attempt.setData} />
        ) : (
          <Navigate to={`/attempts/${attemptId}/result`} replace />
        )
      }
    </Await>
  );
}
