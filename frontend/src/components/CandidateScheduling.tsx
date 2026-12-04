import { useEffect, useState } from "react";
import { candidateApi, type AvailabilitySlot, type InterviewBooking } from "../lib/api";

export function CandidateScheduling() {
  const [slots, setSlots] = useState<AvailabilitySlot[]>([]); const [bookings, setBookings] = useState<InterviewBooking[]>([]); const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function refresh() { const [s, b] = await Promise.all([candidateApi<AvailabilitySlot[]>("/availability"), candidateApi<InterviewBooking[]>("/bookings")]); setSlots(s); setBookings(b); }
  useEffect(() => { void refresh().catch(() => setError("Scheduling is temporarily unavailable.")); }, []);
  async function mutate(path: string, body: object) { setBusy(true); setError(""); try { await candidateApi(path, { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() }, body: JSON.stringify(body) }); await refresh(); } catch (reason) { setError(reason instanceof Error ? reason.message : "The schedule could not be updated."); } finally { setBusy(false); } }
  const active = bookings.find((item) => item.status === "confirmed");
  return <section className="candidate-scheduling" aria-labelledby="candidate-scheduling-title"><h2 id="candidate-scheduling-title">Interview schedule</h2><p>Times include the selected IANA time zone.</p>{active ? <div className="schedule-booking"><strong>{new Date(active.scheduled_start).toLocaleString()}</strong><span>{active.timezone}</span><button className="secondary-button" disabled={busy} onClick={() => void mutate(`/bookings/${active.id}/cancel`, { reason: "Cancelled by candidate" })}>Cancel booking</button></div> : slots.length ? <div className="schedule-slots">{slots.map((slot) => <button disabled={busy || !slot.available} key={slot.id} onClick={() => void mutate("/bookings", { slot_id: slot.id })}><strong>{new Date(slot.start_at).toLocaleString()}</strong><span>{slot.timezone}</span><small>{slot.available ? "Select and confirm" : "Unavailable"}</small></button>)}</div> : <p>No interview times are available yet.</p>}{error && <p className="form-error" role="status">{error}</p>}</section>;
}
