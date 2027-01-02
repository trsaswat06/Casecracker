import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { get, post } from "../api";
import { Badges, LevelBar, Stamp } from "../components/Game";
import { Alert, Await, Button, Difficulty, Field, Panel } from "../components/ui";
import { DIFFICULTY, number } from "../format";
import { useLoad } from "../useLoad";

const STATUS = { NOT_STARTED: "Not started", IN_PROGRESS: "In progress", COMPLETED: "Completed" };
const ACTION = { NOT_STARTED: "Start case", IN_PROGRESS: "Resume case", COMPLETED: "Try again" };
const EMPTY = { text: "", domain: "", difficulty: "", status: "" };

function CaseCard({ item, busy, onOpen }) {
  return (
    <li className="flex flex-col">
      {/* The folder tab carries the category, like a label on a paper case file. */}
      <div className="w-fit max-w-[85%] rounded-t-lg border border-b-0 border-line bg-brand-soft px-4 pt-2 pb-1 text-sm font-semibold text-brand-dark">
        {item.domain}
      </div>
      <article className="flex flex-1 flex-col gap-3 rounded-lg rounded-tl-none border border-line bg-surface p-5">
        <div className="flex items-start justify-between gap-3">
          <h2 className="text-xl">{item.title}</h2>
          {item.best_score !== null && <Stamp className="shrink-0">Closed</Stamp>}
        </div>
        <p className="flex-1 text-muted">{item.problem_statement}</p>
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <Difficulty level={item.difficulty} />
          <span>
            {STATUS[item.status]}
            {item.best_score !== null && <strong>, best {number(Math.round(item.best_score * 10) / 10)}/100</strong>}
          </span>
        </div>
        <Button
          look={item.status === "COMPLETED" ? "secondary" : "primary"}
          busy={busy}
          onClick={onOpen}
          aria-label={`${ACTION[item.status]}: ${item.title}`}
        >
          {busy ? "Opening…" : ACTION[item.status]}
        </Button>
      </article>
    </li>
  );
}

export default function Library() {
  const cases = useLoad(() => get("/cases"), []);
  const progress = useLoad(() => get("/progress"), []);
  const [filters, setFilters] = useState(EMPTY);
  const [opening, setOpening] = useState(null);
  const [error, setError] = useState(null);
  const navigate = useNavigate();

  async function open(id) {
    setOpening(id);
    setError(null);
    try {
      const { attempt_id } = await post(`/cases/${id}/attempts`);
      navigate(`/attempts/${attempt_id}`);
    } catch (e) {
      setError(e.message);
      setOpening(null);
      cases.reload();
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-4">
        <div>
          <h1 className="text-3xl">Case library</h1>
          <p className="mt-1 text-muted">Pick a business in trouble and find out what went wrong.</p>
        </div>
        {progress.data && (
          <div className="w-full sm:w-72">
            <LevelBar progress={progress.data} />
          </div>
        )}
      </div>
      {error && <Alert>{error}</Alert>}
      <Await load={cases} what="Loading cases">
        {(all) => {
          const text = filters.text.trim().toLowerCase();
          const shown = all.filter(
            (c) =>
              `${c.title} ${c.domain} ${c.problem_statement}`.toLowerCase().includes(text) &&
              ["domain", "difficulty", "status"].every((key) => !filters[key] || c[key] === filters[key]),
          );
          const set = (key) => (event) => setFilters({ ...filters, [key]: event.target.value });
          const select = (key, label, options) => (
            <Field label={label}>
              {(props) => (
                <select value={filters[key]} onChange={set(key)} {...props}>
                  <option value="">All</option>
                  {options.map(([value, name]) => (
                    <option key={value} value={value}>{name}</option>
                  ))}
                </select>
              )}
            </Field>
          );
          return (
            <>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Field label="Search">
                  {(props) => <input type="search" value={filters.text} onChange={set("text")} {...props} />}
                </Field>
                {select("domain", "Category", [...new Set(all.map((c) => c.domain))].sort().map((d) => [d, d]))}
                {select("difficulty", "Difficulty", Object.entries(DIFFICULTY))}
                {select("status", "Status", Object.entries(STATUS))}
              </div>
              {shown.length ? (
                <ul className="grid gap-x-5 gap-y-6 md:grid-cols-2 xl:grid-cols-3">
                  {shown.map((c) => (
                    <CaseCard key={c.id} item={c} busy={opening === c.id} onOpen={() => open(c.id)} />
                  ))}
                </ul>
              ) : (
                <div className="space-y-3 py-12 text-center">
                  <p>{all.length ? "No case matches these filters." : "No case has been published yet."}</p>
                  {all.length > 0 && (
                    <Button look="secondary" onClick={() => setFilters(EMPTY)}>Clear filters</Button>
                  )}
                </div>
              )}
            </>
          );
        }}
      </Await>
      {progress.data && (
        <Panel>
          <Badges badges={progress.data.badges} />
        </Panel>
      )}
    </div>
  );
}
