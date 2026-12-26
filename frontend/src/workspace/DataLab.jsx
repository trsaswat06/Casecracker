import { lazy, Suspense, useEffect, useState } from "react";

import { api, get, post } from "../api";
import { Alert, Button, Field, inputClass, Panel, Segments } from "../components/ui";
import { number } from "../format";

const ChartView = lazy(() => import("./ChartView"));

const VIEWS = [
  { id: "table", label: "Table" },
  { id: "chart", label: "Chart" },
  { id: "summary", label: "Summary" },
  { id: "change", label: "Percentage change" },
];
const AGGS = { sum: "Sum", mean: "Average", median: "Median", min: "Lowest", max: "Highest", count: "Number of rows", ratio: "Ratio" };
const TEXT_OPS = { "==": "is", "!=": "is not", contains: "contains" };
const NUMBER_OPS = { "==": "=", "!=": "≠", ">": ">", ">=": "≥", "<": "<", "<=": "≤" };
const DATE_OPS = { "==": "on", ">=": "from", "<=": "up to" };
const opsFor = (column) => ({ number: NUMBER_OPS, date: DATE_OPS })[column.type] ?? TEXT_OPS;

/** Run a Data Lab request whenever it changes. Keeps the last result on screen while loading. */
function useLab(path, body) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const key = body && JSON.stringify(body);
  useEffect(() => {
    if (!key) return undefined;
    let current = true;
    setState((s) => ({ ...s, loading: true }));
    const timer = setTimeout(() => {
      post(path, JSON.parse(key)).then(
        (data) => current && setState({ data, error: null, loading: false }),
        (error) => current && setState({ data: null, error: error.message, loading: false }),
      );
    }, 200);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [path, key]);
  return state;
}

const header = (c) => (c.unit ? `${c.label} (${c.unit})` : c.label);
const cell = (column, value) => (column.type === "number" ? number(value) : (value ?? "–"));

function Select({ options, ...props }) {
  return (
    <select {...props}>
      {options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>
  );
}

function FilterRow({ base, columns, filter, onChange, onRemove }) {
  const column = columns.find((c) => c.name === filter.column);
  const [values, setValues] = useState([]);
  const listed = column.type === "text" && filter.op !== "contains";

  useEffect(() => {
    if (column.type !== "text") return undefined;
    let current = true;
    get(`${base}/values/${column.name}`).then((r) => current && setValues(r.values), () => current && setValues([]));
    return () => {
      current = false;
    };
  }, [base, column.name, column.type]);

  return (
    <li className="grid grid-cols-2 items-center gap-2 sm:grid-cols-[1fr_7rem_1fr_auto]">
      <Select
        aria-label="Filter column" className={inputClass} value={filter.column}
        options={columns.map((c) => [c.name, c.label])}
        onChange={(e) => onChange({ column: e.target.value, op: "==", value: "" })}
      />
      <Select
        aria-label="Filter condition" className={inputClass} value={filter.op} options={Object.entries(opsFor(column))}
        onChange={(e) => onChange({ ...filter, op: e.target.value })}
      />
      {listed ? (
        <Select
          aria-label="Filter value" className={inputClass} value={filter.value}
          options={[["", "Choose…"], ...values.map((v) => [v, v])]}
          onChange={(e) => onChange({ ...filter, value: e.target.value })}
        />
      ) : (
        <input
          aria-label="Filter value" className={inputClass} value={filter.value}
          type={{ number: "number", date: "date" }[column.type] ?? "text"} step="any"
          onChange={(e) => onChange({ ...filter, value: e.target.value })}
        />
      )}
      <Button look="quiet" onClick={onRemove} aria-label={`Remove the filter on ${column.label}`}>Remove</Button>
    </li>
  );
}

function TableView({ base, columns, filters }) {
  const [sort, setSort] = useState({ sort: null, descending: false });
  const [page, setPage] = useState(1);
  const filterKey = JSON.stringify(filters);
  const [lastKey, setLastKey] = useState(filterKey);
  if (filterKey !== lastKey) {
    setLastKey(filterKey);
    setPage(1);
  }
  const { data, error } = useLab(`${base}/table`, { filters, ...sort, page, page_size: 15 });
  if (error) return <Alert>{error}</Alert>;
  if (!data) return <p className="py-8 text-muted">Loading rows…</p>;
  if (!data.total) return <p className="py-8">No rows match these filters. Change or remove one to see data.</p>;
  const pages = Math.ceil(data.total / data.page_size);
  return (
    <>
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Dataset table">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr>
              {columns.map((c) => {
                const active = sort.sort === c.name;
                return (
                  <th
                    key={c.name} scope="col"
                    aria-sort={active ? (sort.descending ? "descending" : "ascending") : undefined}
                    className={`border-b-2 border-ink p-0 ${c.type === "number" ? "text-right" : "text-left"}`}
                  >
                    <button
                      type="button"
                      className="min-h-10 px-3 py-2 whitespace-nowrap hover:underline"
                      onClick={() => {
                        setSort({ sort: c.name, descending: active ? !sort.descending : false });
                        setPage(1);
                      }}
                    >
                      {header(c)} <span aria-hidden="true">{active ? (sort.descending ? "↓" : "↑") : ""}</span>
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row, i) => (
              <tr key={i} className="border-b border-line">
                {columns.map((c) => (
                  <td key={c.name} className={`px-3 py-2 whitespace-nowrap ${c.type === "number" ? "text-right tabular-nums" : ""}`}>
                    {cell(c, row[c.name])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
        <span className="flex-1">{number(data.total)} rows, page {data.page} of {pages}</span>
        <Button look="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
        <Button look="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
      </div>
    </>
  );
}

function ChartBuilder({ base, columns, filters }) {
  const numbers = columns.filter((c) => c.type === "number");
  const groups = columns.filter((c) => c.type !== "number");
  const [kind, setKind] = useState("bar");
  const [x, setX] = useState((groups.find((c) => c.type === "text") ?? groups[0] ?? columns[0]).name);
  const [sx, setSx] = useState(numbers[0]?.name);
  const [y, setY] = useState(numbers.at(-1)?.name);
  const [agg, setAgg] = useState("sum");
  const [denominator, setDenominator] = useState(numbers[0]?.name);

  const scatter = kind === "scatter";
  const aggs = kind === "pie" ? ["sum", "count"] : Object.keys(AGGS);
  const usedAgg = aggs.includes(agg) ? agg : "sum";
  const body = scatter
    ? { filters, kind, x: sx, y }
    : { filters, kind, x, y: usedAgg === "count" ? null : y, agg: usedAgg, denominator: usedAgg === "ratio" ? denominator : null };
  const { data, error } = useLab(`${base}/chart`, scatter && numbers.length < 2 ? null : body);
  const find = (name) => columns.find((c) => c.name === name);
  const names = numbers.map((c) => [c.name, c.label]);
  const yLabel = scatter ? header(find(y))
    : usedAgg === "count" ? "Number of rows"
    : usedAgg === "ratio" ? `${find(y).label} ÷ ${find(denominator).label}`
    : `${AGGS[usedAgg]} of ${header(find(y)).replace(/^./, (l) => l.toLowerCase())}`;

  return (
    <div className="space-y-4">
      <Segments
        label="Chart type" value={kind} onChange={setKind}
        options={["bar", "line", "pie", "scatter"].map((id) => ({ id, label: id[0].toUpperCase() + id.slice(1) }))}
      />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {scatter ? (
          <Field label="Across">{(p) => <Select {...p} value={sx} options={names} onChange={(e) => setSx(e.target.value)} />}</Field>
        ) : (
          <>
            <Field label="Group by">
              {(p) => <Select {...p} value={x} options={columns.map((c) => [c.name, c.label])} onChange={(e) => setX(e.target.value)} />}
            </Field>
            <Field label="Calculation">
              {(p) => <Select {...p} value={usedAgg} options={aggs.map((a) => [a, AGGS[a]])} onChange={(e) => setAgg(e.target.value)} />}
            </Field>
          </>
        )}
        {(scatter || usedAgg !== "count") && (
          <Field label={scatter ? "Up" : "Of"}>
            {(p) => <Select {...p} value={y} options={names} onChange={(e) => setY(e.target.value)} />}
          </Field>
        )}
        {!scatter && usedAgg === "ratio" && (
          <Field label="Divided by">
            {(p) => <Select {...p} value={denominator} options={names} onChange={(e) => setDenominator(e.target.value)} />}
          </Field>
        )}
      </div>
      <p className="text-sm text-muted">
        {scatter ? "A scatter chart compares two number columns, one dot per row."
          : kind === "pie" ? "A pie chart shows parts of a whole, so averages and ratios are not available."
          : "Text columns cannot be added up, so only number columns appear under “Of”."}
      </p>
      {scatter && numbers.length < 2 ? <p>This dataset has only one number column, so it cannot make a scatter chart.</p>
        : error ? <Alert>{error}</Alert>
        : !data ? <p className="py-8 text-muted">Drawing the chart…</p>
        : !data.points.length ? <p className="py-8">No rows match these filters. Change or remove one to see data.</p>
        : (
          <Suspense fallback={<p className="py-8 text-muted">Drawing the chart…</p>}>
            <ChartView kind={kind} data={data} xLabel={header(find(scatter ? sx : x))} yLabel={yLabel} />
          </Suspense>
        )}
    </div>
  );
}

function SummaryView({ base, columns, filters }) {
  const numbers = columns.filter((c) => c.type === "number");
  const groups = columns.filter((c) => c.type !== "number");
  const [group, setGroup] = useState((groups.find((c) => c.type === "text") ?? groups[0])?.name ?? "");
  const [measures, setMeasures] = useState([{ agg: "sum", column: numbers.at(-1).name, denominator: numbers[0].name }]);
  const body = {
    filters, group_by: group || null,
    measures: measures.map((m) => ({
      agg: m.agg, column: m.agg === "count" ? null : m.column, denominator: m.agg === "ratio" ? m.denominator : null,
    })),
  };
  const { data, error } = useLab(`${base}/summary`, body);
  const names = numbers.map((c) => [c.name, c.label]);
  const label = (name) => columns.find((c) => c.name === name)?.label;
  const title = (m) =>
    m.agg === "count" ? "Rows" : m.agg === "ratio" ? `${label(m.column)} ÷ ${label(m.denominator)}` : `${AGGS[m.agg]}: ${label(m.column)}`;
  const show = (m, v) => (m.agg === "ratio" && v !== null ? v.toFixed(4) : number(v));
  const update = (i, part) => setMeasures(measures.map((m, j) => (j === i ? { ...m, ...part } : m)));

  return (
    <div className="space-y-4">
      <div className="max-w-xs">
        <Field label="Group by">
          {(p) => (
            <Select {...p} value={group} onChange={(e) => setGroup(e.target.value)}
              options={[...columns.map((c) => [c.name, c.label]), ["", "No groups, total only"]]} />
          )}
        </Field>
      </div>
      <ul className="space-y-2">
        {measures.map((m, i) => (
          <li key={i} className="flex flex-wrap items-center gap-2">
            <Select aria-label="Calculation" className={`${inputClass} !w-44`} value={m.agg} options={Object.entries(AGGS)}
              onChange={(e) => update(i, { agg: e.target.value })} />
            {m.agg !== "count" && (
              <Select aria-label="Column" className={`${inputClass} !w-52`} value={m.column} options={names}
                onChange={(e) => update(i, { column: e.target.value })} />
            )}
            {m.agg === "ratio" && (
              <>
                <span>÷</span>
                <Select aria-label="Divided by" className={`${inputClass} !w-52`} value={m.denominator} options={names}
                  onChange={(e) => update(i, { denominator: e.target.value })} />
              </>
            )}
            {measures.length > 1 && (
              <Button look="quiet" onClick={() => setMeasures(measures.filter((_, j) => j !== i))}>Remove</Button>
            )}
          </li>
        ))}
      </ul>
      {measures.length < 6 && (
        <Button look="secondary" onClick={() => setMeasures([...measures, { ...measures.at(-1) }])}>Add a calculation</Button>
      )}
      {error && <Alert>{error}</Alert>}
      {data && !data.matching && <p className="py-4">No rows match these filters. Change or remove one to see data.</p>}
      {data?.matching > 0 && data.total.length === measures.length && (
        <div className="max-h-[32rem] overflow-auto" tabIndex={0} role="region" aria-label="Summary table">
          <table className="min-w-full border-collapse text-sm">
            <thead className="sticky top-0 bg-surface">
              <tr>
                <th scope="col" className="border-b-2 border-ink px-3 py-2 text-left">{label(group) ?? ""}</th>
                {measures.map((m, i) => (
                  <th key={i} scope="col" className="border-b-2 border-ink px-3 py-2 text-right">{title(m)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.rows.map((row) => (
                <tr key={row.group} className="border-b border-line">
                  <th scope="row" className="px-3 py-2 text-left font-normal">{row.group ?? "–"}</th>
                  {row.values.map((v, i) => measures[i] && (
                    <td key={i} className="px-3 py-2 text-right tabular-nums">{show(measures[i], v)}</td>
                  ))}
                </tr>
              ))}
              <tr className="font-bold">
                <th scope="row" className="px-3 py-2 text-left">All {number(data.matching)} rows</th>
                {data.total.map((v, i) => (
                  <td key={i} className="px-3 py-2 text-right tabular-nums">{show(measures[i], v)}</td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function ChangeView({ base, columns, filters }) {
  const numbers = columns.filter((c) => c.type === "number");
  const periods = columns.filter((c) => c.type === "text");
  const [column, setColumn] = useState(numbers.at(-1).name);
  const [agg, setAgg] = useState("sum");
  const [period, setPeriod] = useState(periods[0]?.name);
  const [values, setValues] = useState([]);
  const [range, setRange] = useState({ start: "", end: "" });

  useEffect(() => {
    if (!period) return undefined;
    let current = true;
    get(`${base}/values/${period}`).then(
      (r) => {
        if (!current) return;
        setValues(r.values);
        setRange({ start: r.values[0], end: r.values.at(-1) });
      },
      () => current && setValues([]),
    );
    return () => {
      current = false;
    };
  }, [base, period]);

  const { data, error } = useLab(`${base}/change`, range.start ? { filters, column, agg, period, ...range } : null);
  if (!period) return <p>This dataset has no text column to compare.</p>;
  const unit = columns.find((c) => c.name === column).unit;
  const options = values.map((v) => [v, v]);
  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Field label="Calculation">
          {(p) => <Select {...p} value={agg} options={["sum", "mean", "median"].map((a) => [a, AGGS[a]])} onChange={(e) => setAgg(e.target.value)} />}
        </Field>
        <Field label="Of">
          {(p) => <Select {...p} value={column} options={numbers.map((c) => [c.name, c.label])} onChange={(e) => setColumn(e.target.value)} />}
        </Field>
        <Field label="Compare by">
          {(p) => <Select {...p} value={period} options={periods.map((c) => [c.name, c.label])} onChange={(e) => setPeriod(e.target.value)} />}
        </Field>
        <Field label="From">
          {(p) => <Select {...p} value={range.start} options={options} onChange={(e) => setRange({ ...range, start: e.target.value })} />}
        </Field>
        <Field label="To">
          {(p) => <Select {...p} value={range.end} options={options} onChange={(e) => setRange({ ...range, end: e.target.value })} />}
        </Field>
      </div>
      {error && <Alert>{error}</Alert>}
      {data && (
        <p aria-live="polite" className="text-lg">
          {data.value === null ? "There is no value to compare for this choice." : (
            <>
              {range.start} {number(data.before, unit)}, {range.end} {number(data.after, unit)}:{" "}
              <strong className="font-display text-3xl">{data.value > 0 ? "+" : ""}{number(data.value, "%")}</strong>
            </>
          )}
        </p>
      )}
    </div>
  );
}

function Lab({ base, dataset }) {
  const { columns } = dataset;
  const [view, setView] = useState("table");
  const [filters, setFilters] = useState([]);
  const [error, setError] = useState(null);
  // A filter counts once it has a value.
  const active = filters
    .filter((f) => f.value !== "")
    .map((f) => (columns.find((c) => c.name === f.column).type === "number" ? { ...f, value: Number(f.value) } : f));
  const View = { table: TableView, chart: ChartBuilder, summary: SummaryView, change: ChangeView }[view];

  async function download() {
    setError(null);
    try {
      const response = await api("GET", `${base}/csv`, undefined, { raw: true });
      const url = URL.createObjectURL(await response.blob());
      Object.assign(document.createElement("a"), { href: url, download: `${dataset.name}.csv` }).click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <Panel className="space-y-5">
      <div className="space-y-2">
        {filters.length > 0 && (
          <ul className="max-w-3xl space-y-3">
            {filters.map((f, i) => (
              <FilterRow
                key={i} base={base} columns={columns} filter={f}
                onChange={(next) => setFilters(filters.map((x, j) => (j === i ? next : x)))}
                onRemove={() => setFilters(filters.filter((_, j) => j !== i))}
              />
            ))}
          </ul>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Button
            look="secondary"
            onClick={() => {
              const first = columns.find((c) => c.type === "text") ?? columns[0];
              setFilters([...filters, { column: first.name, op: "==", value: "" }]);
            }}
          >
            Add filter
          </Button>
          {filters.length > 0 && <Button look="quiet" onClick={() => setFilters([])}>Clear filters</Button>}
          <Button look="quiet" className="ml-auto" onClick={download}>Download CSV</Button>
        </div>
        {error && <Alert>{error}</Alert>}
      </div>
      <Segments label="View" options={VIEWS} value={view} onChange={setView} />
      <View base={base} columns={columns} filters={active} />
    </Panel>
  );
}

export default function DataLab({ attemptId, datasets, selected, onSelect }) {
  const [opened, setOpened] = useState([selected]);
  if (!opened.includes(selected)) setOpened([...opened, selected]);
  return (
    <div className="space-y-4">
      <Segments label="Dataset" options={datasets.map((d) => ({ id: d.id, label: d.name }))} value={selected} onChange={onSelect} />
      {datasets.filter((d) => opened.includes(d.id)).map((d) => (
        <div key={d.id} hidden={d.id !== selected}>
          <Lab base={`/attempts/${attemptId}/datasets/${d.id}`} dataset={d} />
        </div>
      ))}
    </div>
  );
}
