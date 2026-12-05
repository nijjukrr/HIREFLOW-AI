export function zonedLocalToUtc(value: string, timeZone: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
  if (!match) throw new Error("Choose a valid local date and time.");
  const [, y, m, d, h, min] = match.map(Number); const desired = Date.UTC(y, m - 1, d, h, min);
  const formatter = new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
  let instant = desired;
  for (let i = 0; i < 2; i += 1) { const p = Object.fromEntries(formatter.formatToParts(new Date(instant)).map((x) => [x.type, x.value])); instant += desired - Date.UTC(Number(p.year), Number(p.month) - 1, Number(p.day), Number(p.hour), Number(p.minute)); }
  const p = Object.fromEntries(formatter.formatToParts(new Date(instant)).map((x) => [x.type, x.value]));
  if (`${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}` !== value) throw new Error("That local time does not exist in the selected time zone.");
  return new Date(instant).toISOString();
}
export function formatInZone(value: string, timeZone: string): string { return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short", timeZone }).format(new Date(value)); }
