const whole = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const precise = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const compact = new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 });

export function number(value, unit = "") {
  if (value === null || value === undefined) return "–";
  if (typeof value !== "number") return String(value);
  const text = (Math.abs(value) >= 1000 ? whole : precise).format(Math.abs(value));
  const sign = value < 0 ? "−" : "";
  if (unit === "₹") return `${sign}₹${text}`;
  if (unit === "%") return `${sign}${text}%`;
  return `${sign}${text}${unit ? ` ${unit}` : ""}`;
}

export const short = (value) => (typeof value === "number" ? compact.format(value) : value);

export const day = (iso) =>
  new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

export const DIFFICULTY = { EASY: "Easy", MEDIUM: "Medium", HARD: "Hard" };
export const DIRECTION = { UP: "Goes up", DOWN: "Goes down", SAME: "Stays about the same" };
