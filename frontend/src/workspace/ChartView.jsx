import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Scatter,
  ScatterChart, Tooltip, XAxis, YAxis,
} from "recharts";

import { number, short } from "../format";

const SERIES = [1, 2, 3, 4, 5, 6].map((n) => `var(--color-series-${n})`);
const INK = { fill: "var(--color-muted)", fontSize: 13 };
const axis = { tick: INK, tickLine: false, axisLine: { stroke: "var(--color-line)" } };
const grid = { stroke: "var(--color-line)", vertical: false };
const tooltip = {
  contentStyle: { borderRadius: 6, borderColor: "var(--color-field)", color: "var(--color-ink)" },
  itemStyle: { color: "var(--color-ink)" },
};
const exact = (v) => (Math.abs(v) < 10 ? Number(v.toFixed(4)) : number(v));

/** Draws one result of the /chart endpoint. The Summary view gives the same numbers as a table. */
export default function ChartView({ kind, data, xLabel, yLabel }) {
  const points = data.points.map((p) => ({ ...p, x: p.x ?? "–" }));
  const animate = { isAnimationActive: false };
  // Long names read better along horizontal bars.
  const sideways = kind === "bar" && points.some((p) => String(p.x).length > 8);
  const height = sideways ? Math.max(200, points.length * 40 + 40) : 340;

  const total = points.reduce((sum, p) => sum + p.y, 0);
  const share = (v) => `${((v / total) * 100).toFixed(1)}%`;

  let chart;
  if (kind === "scatter") {
    chart = (
      <ScatterChart margin={{ top: 8, right: 16, bottom: 8 }}>
        <CartesianGrid {...grid} />
        <XAxis type="number" dataKey="x" name={xLabel} tickFormatter={short} domain={["auto", "auto"]} {...axis} />
        <YAxis type="number" dataKey="y" name={yLabel} tickFormatter={short} domain={["auto", "auto"]} width={64} {...axis} />
        <Tooltip {...tooltip} formatter={exact} />
        <Scatter data={points} fill={SERIES[0]} fillOpacity={0.6} {...animate} />
      </ScatterChart>
    );
  } else if (kind === "pie") {
    chart = (
      <PieChart>
        <Tooltip {...tooltip} formatter={(v) => `${exact(v)} (${share(v)})`} />
        <Pie data={points} dataKey="y" nameKey="x" outerRadius="85%" stroke="var(--color-surface)" strokeWidth={2} {...animate}>
          {points.map((p, i) => <Cell key={p.x} fill={SERIES[i]} />)}
        </Pie>
      </PieChart>
    );
  } else if (kind === "line") {
    chart = (
      <LineChart data={points} margin={{ top: 8, right: 16, bottom: 8 }}>
        <CartesianGrid {...grid} />
        <XAxis dataKey="x" minTickGap={24} {...axis} />
        <YAxis tickFormatter={short} width={64} {...axis} />
        <Tooltip {...tooltip} formatter={exact} />
        <Line dataKey="y" name={yLabel} stroke={SERIES[0]} strokeWidth={2} dot={points.length <= 12} {...animate} />
      </LineChart>
    );
  } else {
    chart = (
      <BarChart data={points} layout={sideways ? "vertical" : "horizontal"} margin={{ top: 8, right: 16, bottom: 8 }}>
        <CartesianGrid stroke="var(--color-line)" vertical={sideways} horizontal={!sideways} />
        {sideways ? (
          <>
            <XAxis type="number" tickFormatter={short} {...axis} />
            <YAxis type="category" dataKey="x" width={130} interval={0} {...axis} />
          </>
        ) : (
          <>
            <XAxis dataKey="x" {...axis} />
            <YAxis tickFormatter={short} width={64} {...axis} />
          </>
        )}
        <Tooltip {...tooltip} formatter={exact} cursor={{ fill: "var(--color-page)" }} />
        <Bar dataKey="y" name={yLabel} fill={SERIES[0]} maxBarSize={36} radius={sideways ? [0, 4, 4, 0] : [4, 4, 0, 0]} {...animate} />
      </BarChart>
    );
  }

  return (
    <figure>
      <figcaption className="mb-3 font-semibold">
        {kind === "scatter" ? `${yLabel} against ${xLabel.toLowerCase()}` : `${yLabel} by ${xLabel.toLowerCase()}`}
      </figcaption>
      <ResponsiveContainer width="100%" height={height}>{chart}</ResponsiveContainer>
      {kind === "pie" && (
        <ul className="mt-3 flex flex-wrap justify-center gap-x-6 gap-y-2 text-sm">
          {points.map((p, i) => (
            <li key={p.x} className="flex items-center gap-2">
              <span aria-hidden="true" className="size-3 rounded-sm" style={{ background: SERIES[i] }} />
              {p.x} <strong>{share(p.y)}</strong>
            </li>
          ))}
        </ul>
      )}
      {data.truncated && (
        <p className="mt-2 text-sm text-muted">Only the first {points.length} {kind === "scatter" ? "rows" : "groups"} are shown. Add a filter to narrow it down.</p>
      )}
    </figure>
  );
}
