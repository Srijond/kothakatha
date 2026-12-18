/** Money arrives as decimal strings. 676000.00 -> ৳6,76,000 */
export function num(v: string | number | null | undefined): string {
  const s = typeof v === "number" ? v.toFixed(2) : String(v ?? "0");
  const neg = s.startsWith("-");
  const [w, f = ""] = s.replace("-", "").split(".");
  let head = w.slice(0, -3), out = w.slice(-3);
  while (head) { out = head.slice(-2) + "," + out; head = head.slice(0, -2); }
  const frac = f.padEnd(2, "0").slice(0, 2);
  return (neg ? "-" : "") + out + (frac === "00" ? "" : "." + frac);
}
export const taka = (v: string | number | null | undefined) => { const s = num(v); return s.startsWith("-") ? "-৳" + s.slice(1) : "৳" + s; };
export function short(v: number, lang: string): string {
  if (v >= 1e7) return `${+(v / 1e7).toFixed(1)}${lang === "bn" ? " কোটি" : " Cr"}`;
  if (v >= 1e5) return `${+(v / 1e5).toFixed(1)}${lang === "bn" ? " লাখ" : " L"}`;
  if (v >= 1e3) return `${+(v / 1e3).toFixed(0)}${lang === "bn" ? " হাজার" : "k"}`;
  return String(v);
}
const MON = { en: "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" "), bn: "জানু ফেব্রু মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টে অক্টো নভে ডিসে".split(" ") };
export function day(v: string | null | undefined, lang: "bn" | "en", year = true): string {
  if (!v) return "—";
  const [y, m, d] = v.slice(0, 10).split("-");
  return `${+d} ${MON[lang][+m - 1]}${year ? " " + y : ""}`;
}
/** Today in Bangladesh, whatever the device timezone is. */
export const todayBD = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Dhaka" }).format(new Date());
export function addDays(iso: string, n: number) { const d = new Date(iso + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }
export const phone = (p: string | null | undefined) => (p || "").replace("+880", "0");
