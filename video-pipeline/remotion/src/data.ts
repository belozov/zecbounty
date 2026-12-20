// Typed view of public/events.json written by the Playwright recorder.
import raw from "../public/events.json";

export type Ev = {
  t: number; type: "click" | "focus" | "fill"; x: number; y: number; w: number; h: number;
  label: string; step: string; zoom: boolean;
};
export type StepRec = { id: string; start: number; end: number; audio: string; audioDuration: number };
export type Narr = {
  title: string; tagline: string; intro: string; outro_voice: string;
  steps: { id: string; who: string; caption: string; voice: string }[];
};
export type Data = { viewport: { width: number; height: number }; duration: number; outroAudio?: number; sourceScale?: number; steps: StepRec[]; events: Ev[]; narration: Narr };

export const data = raw as unknown as Data;
export const FPS = 30;
export const INTRO = 2 * FPS;
export const OUTRO = Math.round(Math.max(5, (data.outroAudio ?? 0) + 1.2) * FPS);
export const REC = Math.ceil(data.duration * FPS);
export const TOTAL = INTRO + REC + OUTRO;
