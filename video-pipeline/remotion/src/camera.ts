// Camera track: smooth zoom (scale) + pan towards logged click/focus coordinates.
import { data, Ev } from "./data";

export type Cam = { t: number; s: number; x: number; y: number };
const { width: W, height: H } = data.viewport;
const LEAD = 0.6; // seconds of travel before the event
const HOLD = 2.0; // max seconds to stay zoomed on one event
const BACK = 0.75; // seconds to ease back to the full page

function targetScale(e: Ev) {
  const fit = Math.min((W * 0.5) / Math.max(e.w, 1), (H * 0.5) / Math.max(e.h, 1));
  const cap = e.type === "focus" ? 1.4 : 1.45;
  return Math.max(1, Math.min(cap, fit));
}

function clampCenter(s: number, x: number, y: number) {
  const hw = W / (2 * s);
  const hh = H / (2 * s);
  return { x: Math.min(W - hw, Math.max(hw, x)), y: Math.min(H - hh, Math.max(hh, y)) };
}

export function buildTrack(events: Ev[]): Cam[] {
  const zooms = events.filter((e) => e.zoom).sort((a, b) => a.t - b.t);
  const rest: Cam = { t: 0, s: 1, x: W / 2, y: H / 2 };
  const track: Cam[] = [rest];
  zooms.forEach((e, i) => {
    const last = track[track.length - 1];
    const s = targetScale(e);
    const c = clampCenter(s, e.x, e.y);
    const start = e.t - LEAD;
    if (start > last.t) track.push({ ...last, t: start });
    const arrive = Math.max(e.t, last.t + 0.25);
    track.push({ t: arrive, s, ...c });
    const next = zooms[i + 1];
    let holdEnd = arrive + HOLD;
    if (next) holdEnd = Math.min(holdEnd, Math.max(arrive + 0.5, next.t - LEAD));
    track.push({ t: holdEnd, s, ...c });
    if (!next || next.t - LEAD > holdEnd + BACK + 0.3) track.push({ ...rest, t: holdEnd + BACK });
  });
  return track;
}

const ease = (u: number) => (u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2);

export function camAt(track: Cam[], t: number): Cam {
  if (t <= track[0].t) return track[0];
  for (let i = 1; i < track.length; i++) {
    const a = track[i - 1];
    const b = track[i];
    if (t <= b.t) {
      const u = b.t === a.t ? 1 : ease((t - a.t) / (b.t - a.t));
      return { t, s: a.s + (b.s - a.s) * u, x: a.x + (b.x - a.x) * u, y: a.y + (b.y - a.y) * u };
    }
  }
  return track[track.length - 1];
}

// Cursor: glides into each click/fill position, fades after a few idle seconds.
export function cursorAt(events: Ev[], t: number) {
  const pts = events.filter((e) => e.type !== "focus").sort((a, b) => a.t - b.t);
  if (!pts.length || t < pts[0].t - 0.8) return null;
  let prev = pts[0];
  for (const e of pts) {
    if (e.t <= t) { prev = e; continue; }
    if (t >= e.t - 0.7) {
      const u = ease(Math.min(1, (t - (e.t - 0.7)) / 0.7));
      return { x: prev.x + (e.x - prev.x) * u, y: prev.y + (e.y - prev.y) * u, opacity: 1 };
    }
    break;
  }
  const idle = t - prev.t;
  return { x: prev.x, y: prev.y, opacity: idle < 2.5 ? 1 : Math.max(0, 1 - (idle - 2.5) / 0.6) };
}
