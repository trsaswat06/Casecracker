import { useId } from "react";

import { DIFFICULTY } from "../format";

const BUTTONS = {
  primary: "bg-brand text-white hover:bg-brand-dark disabled:bg-field",
  secondary: "border border-field bg-surface text-ink hover:bg-brand-soft disabled:text-field",
  quiet: "text-brand underline underline-offset-4 hover:text-brand-dark",
};

export function Button({ look = "primary", busy = false, className = "", children, ...props }) {
  const size = look === "quiet" ? "px-1 py-1" : "min-h-11 px-4 py-2";
  return (
    <button
      type="button"
      {...props}
      disabled={busy || props.disabled}
      aria-busy={busy || undefined}
      className={`inline-flex items-center justify-center gap-2 rounded-md font-semibold transition-colors disabled:cursor-not-allowed ${size} ${BUTTONS[look]} ${className}`}
    >
      {children}
    </button>
  );
}

export const inputClass =
  "min-h-11 w-full rounded-md border border-field bg-surface px-3 py-2 text-ink aria-invalid:border-2 aria-invalid:border-bad";

/** A labelled control. `children` is a function that receives the props for the input. */
export function Field({ label, hint, error, children }) {
  const id = useId();
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div>
      <label htmlFor={id} className="mb-1 block font-semibold">
        {label}
      </label>
      {hint && (
        <p id={`${id}-hint`} className="mb-1 text-sm text-muted">
          {hint}
        </p>
      )}
      {children({
        id,
        className: inputClass,
        "aria-describedby": described || undefined,
        "aria-invalid": error ? true : undefined,
      })}
      {error && (
        <p id={`${id}-error`} className="mt-1 text-sm font-semibold text-bad">
          {error}
        </p>
      )}
    </div>
  );
}

export function Alert({ children, action }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-md border border-bad bg-bad-soft px-4 py-3">
      <p className="flex-1">{children}</p>
      {action}
    </div>
  );
}

export function Loading({ what = "Loading" }) {
  return (
    <p role="status" className="py-16 text-center text-muted">
      {what}…
    </p>
  );
}

/** Shows an error with a retry, or a loading note, until there is data. */
export function Await({ load, what, children }) {
  if (load.error) {
    return <Alert action={<Button look="secondary" onClick={load.reload}>Try again</Button>}>{load.error.message}</Alert>;
  }
  return load.data ? children(load.data) : <Loading what={what} />;
}

export function Panel({ className = "", ...props }) {
  return <section className={`rounded-lg border border-line bg-surface p-4 sm:p-6 ${className}`} {...props} />;
}

/** Difficulty as filled pips plus the word, so it does not depend on colour. */
export function Difficulty({ level }) {
  const filled = { EASY: 1, MEDIUM: 2, HARD: 3 }[level];
  return (
    <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
      <span aria-hidden="true" className="flex gap-0.5">
        {[1, 2, 3].map((n) => (
          <span key={n} className={`h-3 w-1.5 rounded-sm ${n <= filled ? "bg-brand" : "bg-line"}`} />
        ))}
      </span>
      {DIFFICULTY[level]}
    </span>
  );
}

/** Plain case text: blank lines split paragraphs and lines starting with "- " make a list. */
export function CaseText({ text, className = "" }) {
  return (
    <div className={`max-w-[68ch] space-y-3 leading-relaxed ${className}`}>
      {text.split(/\n\s*\n/).map((block, i) => {
        const lines = block.split("\n");
        const parts = [];
        for (const line of lines) {
          const item = line.startsWith("- ");
          const last = parts.at(-1);
          if (item && last?.list) last.lines.push(line.slice(2));
          else if (!item && last && !last.list) last.lines.push(line);
          else parts.push({ list: item, lines: [item ? line.slice(2) : line] });
        }
        return parts.map((part, j) =>
          part.list ? (
            <ul key={`${i}-${j}`} className="list-disc space-y-1 pl-6">
              {part.lines.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          ) : (
            <p key={`${i}-${j}`} className="whitespace-pre-line">
              {part.lines.join("\n")}
            </p>
          ),
        );
      })}
    </div>
  );
}

/** A row of choices where one is on, such as chart types. */
export function Segments({ label, options, value, onChange }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1 rounded-md bg-page p-1">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          aria-pressed={o.id === value}
          onClick={() => onChange(o.id)}
          className="min-h-10 rounded px-3 py-1.5 text-sm font-semibold text-muted hover:text-ink aria-pressed:bg-surface aria-pressed:text-ink aria-pressed:shadow-sm"
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
