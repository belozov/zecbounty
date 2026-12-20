import React, { useMemo } from "react";
import {
  AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, interpolate, spring, staticFile,
  useCurrentFrame, useVideoConfig, Easing,
} from "remotion";
import { data, FPS, INTRO, REC, OUTRO, TOTAL } from "./data";
import { buildTrack, camAt, cursorAt } from "./camera";

const GOLD = "#f4b728";
const FONT = '"Segoe UI", Inter, "Helvetica Neue", Arial, sans-serif';
const { width: VW, height: VH } = data.viewport;
// Playwright paints a smaller CSS viewport into the top-left of the frame; scale that region up to fill.
const SRC = data.sourceScale ?? 1;
const FRAME_W = 1520;
const SCALE = FRAME_W / VW;
const FRAME_H = VH * SCALE;
const BAR = 40;
const LEFT = (1920 - FRAME_W) / 2;
const TOP = 34;

const clampOpts = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

function Background() {
  const f = useCurrentFrame();
  const a = (f / TOTAL) * 360;
  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(1200px 800px at ${20 + 10 * Math.sin((a * Math.PI) / 180)}% 10%, rgba(244,183,40,.38), transparent 60%),
          radial-gradient(1000px 700px at ${85 - 8 * Math.cos((a * Math.PI) / 180)}% 95%, rgba(90,120,255,.30), transparent 60%),
          linear-gradient(135deg, #0f1424 0%, #1b1530 50%, #0c1a22 100%)`,
      }}
    />
  );
}

function Logo({ size }: { size: number }) {
  return <Img src={staticFile("logo.svg")} style={{ width: size, height: size }} />;
}

function Intro() {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame: f, fps, config: { damping: 14, mass: 0.7 } });
  const fadeOut = interpolate(f, [INTRO - 12, INTRO], [1, 0], clampOpts);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", opacity: fadeOut, fontFamily: FONT, color: "#fff" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 28, transform: `scale(${0.85 + 0.15 * pop})`, opacity: pop }}>
        <Logo size={120} />
        <div style={{ fontSize: 112, fontWeight: 800, letterSpacing: -2 }}>{data.narration.title}</div>
      </div>
      <div style={{ marginTop: 26, fontSize: 36, opacity: interpolate(f, [12, 28], [0, 0.9], clampOpts), transform: `translateY(${interpolate(f, [12, 28], [16, 0], clampOpts)}px)` }}>
        {data.narration.tagline}
      </div>
      <div style={{ marginTop: 18, fontSize: 22, color: GOLD, opacity: interpolate(f, [22, 38], [0, 1], clampOpts) }}>
        {data.narration.intro}
      </div>
    </AbsoluteFill>
  );
}

function Outro() {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame: f - 8, fps, config: { damping: 15 } });
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", fontFamily: FONT, color: "#fff", opacity: interpolate(f, [0, 10], [0, 1], clampOpts) }}>
      <div style={{ display: "flex", alignItems: "center", gap: 26, transform: `scale(${0.9 + 0.1 * pop})`, opacity: pop }}>
        <Logo size={104} />
        <div style={{ fontSize: 100, fontWeight: 800, letterSpacing: -2 }}>{data.narration.title}</div>
      </div>
      <div style={{ marginTop: 24, fontSize: 34, opacity: 0.92 }}>{data.narration.tagline}</div>
      <div style={{ marginTop: 34, display: "flex", gap: 14, opacity: interpolate(f, [20, 36], [0, 1], clampOpts) }}>
        {["Track IV · Governance & Coordination", "Overpay · Open for Business", "github.com/belozov/zecbounty"].map((t) => (
          <div key={t} style={{ fontSize: 22, padding: "10px 18px", borderRadius: 999, background: "rgba(255,255,255,.1)", border: "1px solid rgba(255,255,255,.18)" }}>{t}</div>
        ))}
      </div>
      <Audio src={staticFile("audio/outro.mp3")} />
    </AbsoluteFill>
  );
}

function Ripples({ t }: { t: number }) {
  return (
    <>
      {data.events.filter((e) => e.type !== "focus" && t >= e.t && t < e.t + 0.7).map((e, i) => {
        const u = (t - e.t) / 0.7;
        const r = 18 + 46 * u;
        return (
          <div key={i} style={{
            position: "absolute", left: e.x - r, top: e.y - r, width: r * 2, height: r * 2, borderRadius: "50%",
            border: `4px solid ${GOLD}`, opacity: 1 - u, boxShadow: `0 0 24px ${GOLD}`,
          }} />
        );
      })}
    </>
  );
}

function Cursor({ t }: { t: number }) {
  const c = cursorAt(data.events, t);
  if (!c || c.opacity <= 0) return null;
  const pressed = data.events.some((e) => e.type !== "focus" && t >= e.t && t < e.t + 0.15);
  return (
    <svg width={34} height={34} viewBox="0 0 24 24" style={{
      position: "absolute", left: c.x - 4, top: c.y - 2, opacity: c.opacity,
      transform: `scale(${pressed ? 0.85 : 1})`, transformOrigin: "4px 2px", filter: "drop-shadow(0 3px 5px rgba(0,0,0,.45))",
    }}>
      <path d="M4 2l15 9.5-6.6 1.4L16.5 21l-3 1.4-4-8.1L4 18.6z" fill="#fff" stroke="#111" strokeWidth={1.4} strokeLinejoin="round" />
    </svg>
  );
}

function Browser() {
  const f = useCurrentFrame(); // relative to recording start
  const t = f / FPS;
  const track = useMemo(() => buildTrack(data.events), []);
  const cam = camAt(track, t);
  const enter = interpolate(f, [0, 18], [0, 1], { ...clampOpts, easing: Easing.out(Easing.cubic) });
  const exit = interpolate(f, [REC - 14, REC], [0, 1], clampOpts);
  const frameScale = 0.94 + 0.06 * enter - 0.06 * exit;
  const tx = -(cam.x * cam.s - VW / 2);
  const ty = -(cam.y * cam.s - VH / 2);
  return (
    <div style={{
      position: "absolute", left: LEFT, top: TOP, width: FRAME_W, height: FRAME_H + BAR,
      transform: `scale(${frameScale})`, opacity: enter * (1 - exit), borderRadius: 18, overflow: "hidden",
      boxShadow: "0 40px 90px rgba(0,0,0,.55), 0 0 0 1px rgba(255,255,255,.12)", background: "#fff",
    }}>
      <div style={{ height: BAR, background: "#f1f1f3", display: "flex", alignItems: "center", gap: 9, padding: "0 16px", borderBottom: "1px solid #ddd" }}>
        {["#ff5f57", "#febc2e", "#28c840"].map((c) => <div key={c} style={{ width: 13, height: 13, borderRadius: 7, background: c }} />)}
        <div style={{ marginLeft: 18, flex: 1, maxWidth: 560, height: 26, borderRadius: 8, background: "#fff", border: "1px solid #ddd", fontFamily: FONT, fontSize: 15, color: "#555", display: "flex", alignItems: "center", padding: "0 12px" }}>
          localhost:3010 · ZecBounty
        </div>
      </div>
      <div style={{ position: "relative", width: FRAME_W, height: FRAME_H, overflow: "hidden" }}>
        <div style={{ position: "absolute", left: 0, top: 0, width: VW, height: VH, transformOrigin: "0 0", transform: `scale(${SCALE}) translate(${tx}px, ${ty}px) scale(${cam.s})` }}>
          <div style={{ position: "absolute", left: 0, top: 0, width: VW, height: VH, overflow: "hidden" }}>
            <OffthreadVideo src={staticFile("recording.webm")} style={{ width: VW * SRC, height: VH * SRC, maxWidth: "none" }} muted />
          </div>
          <Ripples t={t} />
          <Cursor t={t} />
        </div>
      </div>
    </div>
  );
}

function CaptionBar() {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / FPS;
  const steps = data.steps;
  const idx = steps.findIndex((s) => t >= s.start && t < s.end);
  if (idx < 0) return null;
  const s = steps[idx];
  const n = data.narration.steps.find((x) => x.id === s.id);
  if (!n) return null;
  const local = f - Math.round(s.start * FPS);
  const left = Math.round(s.end * FPS) - f;
  const inn = spring({ frame: local, fps, config: { damping: 16, mass: 0.6 } });
  const out = interpolate(left, [0, 8], [0, 1], clampOpts);
  const prog = Math.min(1, (t - s.start) / Math.max(0.1, s.end - s.start));
  const words = n.caption.split(" ");
  return (
    <div style={{
      position: "absolute", left: "50%", bottom: 38, width: 1240, transform: `translateX(-50%) translateY(${(1 - inn) * 30}px)`,
      opacity: inn * out, fontFamily: FONT, color: "#fff", borderRadius: 16, overflow: "hidden",
      background: "rgba(12,14,22,.78)", backdropFilter: "blur(14px)", boxShadow: "0 18px 50px rgba(0,0,0,.45)", border: "1px solid rgba(255,255,255,.12)",
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 18, padding: "18px 24px 16px" }}>
        <div style={{ fontSize: 18, fontWeight: 700, color: "#111", background: GOLD, borderRadius: 9, padding: "5px 10px", fontVariantNumeric: "tabular-nums" }}>
          {String(idx + 1).padStart(2, "0")}/{steps.length}
        </div>
        <div style={{ fontSize: 27, lineHeight: 1.3, flex: 1 }}>
          {n.who && <b style={{ color: GOLD }}>{n.who} · </b>}
          {words.map((w, i) => (
            <span key={i} style={{ opacity: interpolate(local, [4 + i * 1.6, 10 + i * 1.6], [0, 1], clampOpts) }}>{w} </span>
          ))}
        </div>
        <div style={{ fontSize: 15, opacity: 0.6, whiteSpace: "nowrap" }}>Simulation · test coins</div>
      </div>
      <div style={{ height: 4, background: "rgba(255,255,255,.12)" }}>
        <div style={{ height: 4, width: `${prog * 100}%`, background: GOLD }} />
      </div>
    </div>
  );
}

export const Demo: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: "#0f1424" }}>
    <Background />
    <Sequence durationInFrames={INTRO + 6}><Intro /></Sequence>
    <Sequence from={INTRO} durationInFrames={REC}>
      <Browser />
      <CaptionBar />
      {data.steps.map((s) => (
        <Sequence key={s.id} from={Math.round(s.start * FPS)} durationInFrames={Math.ceil(s.audioDuration * FPS) + 2}>
          <Audio src={staticFile(s.audio)} />
        </Sequence>
      ))}
    </Sequence>
    <Sequence from={INTRO + REC} durationInFrames={OUTRO}><Outro /></Sequence>
  </AbsoluteFill>
);
