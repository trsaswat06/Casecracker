import { number } from "../format";

const TITLES = ["Trainee", "Analyst", "Senior Analyst", "Consultant", "Senior Consultant", "Partner"];
export const levelTitle = (level) => TITLES[Math.min(level, TITLES.length) - 1];

/** A message from the client, at the start and the end of a case. */
export function ClientMessage({ client, role, children }) {
  return (
    <figure className="rounded-lg rounded-bl-none bg-brand-soft p-5 sm:p-6">
      <figcaption className="mb-2">
        <span className="font-display text-lg font-bold">{client}</span>
        <span className="text-muted">, {role}</span>
      </figcaption>
      <blockquote className="max-w-[60ch] text-lg leading-relaxed">{children}</blockquote>
    </figure>
  );
}

/** A rubber stamp, as on a closed case file. */
export function Stamp({ children, className = "" }) {
  return (
    <span
      className={`inline-block -rotate-6 rounded border-[3px] border-double border-brand px-2 py-0.5 font-display text-sm font-extrabold tracking-wide text-brand uppercase ${className}`}
    >
      {children}
    </span>
  );
}

export function LevelBar({ progress }) {
  const { level, xp, level_xp: now, xp_per_level: size } = progress;
  return (
    <div>
      <p className="flex flex-wrap items-baseline justify-between gap-x-4">
        <span>
          <strong className="font-display text-xl">Level {level}</strong>
          <span className="text-muted"> {levelTitle(level)}</span>
        </span>
        <span className="text-sm tabular-nums">{number(xp)} XP</span>
      </p>
      <div className="mt-2 h-3 overflow-hidden rounded bg-line">
        <div className="h-full bg-brand" style={{ width: `${(now / size) * 100}%` }} />
      </div>
      <p className="mt-1 text-sm text-muted">{number(size - now)} XP to level {level + 1}</p>
    </div>
  );
}

export function Badges({ badges }) {
  const earned = badges.filter((b) => b.earned_at);
  return (
    <div>
      <h2 className="text-lg">Badges <span className="text-base font-normal text-muted">{earned.length} of {badges.length}</span></h2>
      <ul className="mt-2 flex flex-wrap gap-2">
        {badges.map((b) => (
          <li
            key={b.code}
            className={`rounded-md border px-3 py-1.5 text-sm ${b.earned_at ? "border-brand bg-brand-soft" : "border-dashed border-field text-muted"}`}
          >
            <span className="block font-semibold">{b.name}</span>
            {b.description}
            <span className="sr-only">{b.earned_at ? " Earned." : " Not earned yet."}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
