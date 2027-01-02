import { number } from "../format";

function Change({ before, after, better }) {
  const change = before ? ((after - before) / Math.abs(before)) * 100 : 0;
  if (Math.abs(change) < 0.05) return <span className="text-muted">No change</span>;
  const good = change > 0 === (better === "up");
  return (
    <span className={`font-semibold ${good ? "text-good" : "text-bad"}`}>
      {change > 0 ? "▲" : "▼"} {number(Math.abs(change), "%")}
      <span className="sr-only">{change > 0 ? " up" : " down"}, {good ? "better" : "worse"}</span>
    </span>
  );
}

function Bar({ label, value, scale, unit, className }) {
  return (
    <div className="grid grid-cols-[3.5rem_1fr_6rem] items-center gap-2 text-sm">
      <span className="text-muted">{label}</span>
      <div className="h-3">
        <div className={`h-full rounded-r ${className}`} style={{ width: `${(Math.max(0, value) / scale) * 100}%` }} />
      </div>
      <span className="text-right font-semibold tabular-nums">{number(value, unit)}</span>
    </div>
  );
}

/** Before-and-after bars. Each metric has its own scale, because their units differ. */
export default function Outcome({ metrics, objectives, outcome }) {
  return (
    <div className="grid gap-x-8 gap-y-6 md:grid-cols-2">
      {metrics.map((m) => {
        const before = outcome.baseline[m.key];
        const after = outcome.simulated[m.key];
        const target = objectives.find((o) => o.metric === m.key)?.target;
        const scale = Math.max(before, after, target ?? 0, 0) * 1.02 || 1;
        const met = target !== undefined && (m.better === "up" ? after >= target : after <= target);
        return (
          <div key={m.key}>
            <div className="mb-2 flex items-baseline justify-between gap-3">
              <h3 className="font-semibold">{m.label}</h3>
              <Change before={before} after={after} better={m.better} />
            </div>
            <div className="space-y-1">
              <Bar label="Before" value={before} scale={scale} unit={m.unit} className="bg-field" />
              <Bar label="After" value={after} scale={scale} unit={m.unit} className="bg-series-1" />
              {target !== undefined && (
                <div className="grid grid-cols-[3.5rem_1fr_6rem] items-center gap-2 text-sm">
                  <span className="text-muted">Target</span>
                  <div className="relative h-3">
                    <div className="absolute h-full w-0.5 bg-ink" style={{ left: `${(target / scale) * 100}%` }} />
                  </div>
                  <span className="text-right font-semibold tabular-nums">{number(target, m.unit)}</span>
                </div>
              )}
            </div>
            {target !== undefined && (
              <p className="mt-1 text-sm">{met ? "Target met" : `${m.better === "up" ? "Short of" : "Over"} the target by ${number(Math.abs(target - after), m.unit)}`}</p>
            )}
          </div>
        );
      })}
    </div>
  );
}
