// Animated QWELL business support dashboard. Every number comes from data.json (see make_data.py).
import React from "react";
import { AbsoluteFill, Sequence, interpolate, spring, useCurrentFrame, useVideoConfig, Easing } from "remotion";
import data from "./data.json";

const C = { ink: "#24212B", muted: "rgba(36,33,43,.72)", pink: "#E44B7E", surface: "#F5F1EC", track: "#E6E0D9", card: "#FFFFFF" };
const FONT = '"Plus Jakarta Sans", system-ui, -apple-system, "Segoe UI", sans-serif';
const STATUS = {
  likely: { color: "#0aac23", icon: "✓" }, maybe: { color: "#fbb315", icon: "◐", ink: "#0b0b0b" },
  none: { color: "#9b97a0", icon: "○" }, partner: { color: C.ink, icon: "★" }, person: { color: "#f18a59", icon: "!" },
  blocked: { color: "#dc3c3d", icon: "✕" }, closed: { color: "#c9c4be", icon: "–", ink: C.ink },
  duplicate: { color: "#c9c4be", icon: "=", ink: C.ink },
};
const TONE = { good: "#0aac23", warn: "#fbb315", stop: "#dc3c3d" };

// Scene lengths in frames (30 fps)
const S = { title: 90, tiles: 180, bars: 210, cases: 270, pipeline: 180, close: 120 };
export const DURATION = Object.values(S).reduce((a, b) => a + b, 0);

const useIn = (delay = 0) => {
  const frame = useCurrentFrame(), { fps } = useVideoConfig();
  return spring({ frame: frame - delay, fps, config: { damping: 200 } });
};
const fadeOut = (frame, len) => interpolate(frame, [len - 12, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
const countUp = (frame, to, start = 0, dur = 40) =>
  Math.round(interpolate(frame, [start, start + dur], [0, to], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) }));

const Page = ({ children, len }) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: C.surface, color: C.ink, fontFamily: FONT, padding: "72px 110px", justifyContent: "center",
                           opacity: fadeOut(frame, len) }}>
      {children}
    </AbsoluteFill>
  );
};
const Heading = ({ title, sub }) => {
  const p = useIn(0);
  return (
    <div style={{ opacity: p, transform: `translateY(${(1 - p) * 20}px)`, marginBottom: 40 }}>
      <div style={{ fontSize: 56, fontWeight: 800, lineHeight: 1.15 }}>{title}</div>
      {sub && <div style={{ fontSize: 26, color: C.muted, marginTop: 8, fontWeight: 500 }}>{sub}</div>}
    </div>
  );
};
const Card = ({ children, style }) => (
  <div style={{ background: C.card, borderRadius: 24, border: `2px solid ${C.track}`, padding: 32, ...style }}>{children}</div>
);
const Dot = ({ color, icon, ink, size = 34 }) => (
  <span style={{ width: size, height: size, borderRadius: "50%", background: color, color: ink || "#fff", display: "inline-flex",
                 alignItems: "center", justifyContent: "center", fontSize: size * 0.55, fontWeight: 800, flex: "none" }}>{icon}</span>
);

// ---------------------------------------------------------------- scenes

const Title = () => {
  const frame = useCurrentFrame(), p = useIn(5), q = useIn(25);
  return (
    <Page len={S.title}>
      <AbsoluteFill style={{ justifyContent: "center", padding: "0 110px" }}>
        <div style={{ opacity: p, transform: `translateY(${(1 - p) * 30}px)`, fontSize: 92, fontWeight: 800, lineHeight: 1.08 }}>
          Which businesses could<br />support QWELL?
        </div>
        <div style={{ opacity: q, fontSize: 32, color: C.muted, marginTop: 28, fontWeight: 600 }}>
          Business follow-up agent · Track 2 · as of {data.as_of}
        </div>
        <div style={{ opacity: q, marginTop: 36, display: "inline-block", alignSelf: "flex-start", background: C.card,
                      border: `2px solid ${C.track}`, borderRadius: 999, padding: "10px 24px", fontSize: 24, fontWeight: 700 }}>
          Synthetic data for the Impact Lab. Nothing is sent to anyone.
        </div>
      </AbsoluteFill>
    </Page>
  );
};

const Tiles = () => {
  const frame = useCurrentFrame();
  const get = k => data.statuses.find(s => s.key === k).count;
  const tiles = [["Businesses checked", data.checked], ["Likely to support", get("likely")],
                 ["Maybe: need more evidence", get("maybe")], ["A person looks first", get("person")],
                 ["Declined or opted out", get("blocked")]];
  return (
    <Page len={S.tiles}>
      <Heading title="One clause, every business" sub="Opt-outs and closures first. Then public evidence, weighted by confidence and recency." />
      <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 24 }}>
        {tiles.map(([label, v], i) => {
          const d = 15 + i * 10, p = useIn(d);
          return (
            <Card key={label} style={{ opacity: p, transform: `translateY(${(1 - p) * 40}px)` }}>
              <div style={{ fontSize: 88, fontWeight: 800, lineHeight: 1 }}>{countUp(frame, v, d, 45)}</div>
              <div style={{ fontSize: 24, color: C.muted, fontWeight: 600, marginTop: 14 }}>{label}</div>
            </Card>
          );
        })}
      </div>
      <div style={{ marginTop: 48, fontSize: 28, color: C.muted, opacity: useIn(90), fontWeight: 600 }}>
        Never used: political records, identity tags, gift amounts, business size, anything about members.
      </div>
    </Page>
  );
};

const Bars = () => {
  const frame = useCurrentFrame();
  const max = Math.max(...data.statuses.map(s => s.count));
  return (
    <Page len={S.bars}>
      <Heading title="Businesses by status" sub="Each business gets one status: the first rule that matches it." />
      <div style={{ display: "flex", gap: 60 }}>
        <Card style={{ flex: 1.5 }}>
          {data.statuses.map((s, i) => {
            const st = STATUS[s.key], d = 10 + i * 8;
            const grow = interpolate(frame, [d, d + 35], [0, s.count / max], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
            return (
              <div key={s.key} style={{ display: "flex", alignItems: "center", height: 62 }}>
                <div style={{ width: 400, display: "flex", alignItems: "center", gap: 14, fontSize: 24, fontWeight: 700 }}>
                  <Dot {...st} size={30} />{s.label}
                </div>
                <div style={{ flex: 1, height: 30, background: C.surface, borderRadius: 8, position: "relative" }}>
                  <div style={{ width: `${grow * 100}%`, height: "100%", background: st.color, borderRadius: 8 }} />
                </div>
                <div style={{ width: 70, textAlign: "right", fontSize: 26, fontWeight: 800 }}>{countUp(frame, s.count, d, 35)}</div>
              </div>
            );
          })}
        </Card>
        <Card style={{ flex: 1, opacity: useIn(80) }}>
          <div style={{ fontSize: 30, fontWeight: 800, marginBottom: 18 }}>Strongest prospects</div>
          {data.top.map((t, i) => {
            const p = useIn(90 + i * 8);
            return (
              <div key={t.name} style={{ display: "flex", justifyContent: "space-between", fontSize: 26, padding: "14px 0",
                                         borderBottom: `2px solid ${C.surface}`, opacity: p, transform: `translateX(${(1 - p) * 30}px)` }}>
                <span><b>{t.name}</b> <span style={{ color: C.muted }}>· {t.kind}</span></span>
                <b style={{ color: C.pink }}>{t.score}</b>
              </div>
            );
          })}
        </Card>
      </div>
    </Page>
  );
};

const Cases = () => (
  <Page len={S.cases}>
    <Heading title="Today's follow-ups" sub="Who should hear from QWELL next, and what needs you." />
    <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 28 }}>
      {data.cases.map((c, i) => {
        const p = useIn(20 + i * 45);
        return (
          <Card key={c.name} style={{ opacity: p, transform: `translateY(${(1 - p) * 50}px)`, borderTop: `10px solid ${TONE[c.tone]}` }}>
            <div style={{ fontSize: 24, fontWeight: 800, color: TONE[c.tone] === "#fbb315" ? "#8a5a00" : TONE[c.tone], textTransform: "uppercase", letterSpacing: 1 }}>
              {c.column}
            </div>
            <div style={{ fontSize: 40, fontWeight: 800, margin: "10px 0 18px" }}>{c.name}</div>
            <div style={{ fontSize: 20, fontWeight: 700, color: C.muted }}>In their words ({c.note})</div>
            <div style={{ fontSize: 25, lineHeight: 1.4, fontStyle: "italic", margin: "6px 0 20px" }}>“{c.quote}”</div>
            <div style={{ fontSize: 20, fontWeight: 700, color: C.muted }}>Why it's here</div>
            <div style={{ fontSize: 25, lineHeight: 1.4, marginTop: 6 }}>{c.line}</div>
          </Card>
        );
      })}
    </div>
  </Page>
);

const Pipeline = () => {
  const frame = useCurrentFrame();
  const stages = [["ready", "Ready to email", C.pink, "→"], ["emailed", "Emailed, waiting for a reply", C.ink, "✉"],
                  ["needs_details", "Needs more details", "#fbb315", "?"], ["supported", "Supported", "#0aac23", "✓"],
                  ["discarded", "Discarded", "#c9c4be", "✕"]];
  return (
    <Page len={S.pipeline}>
      <Heading title="Outreach pipeline" sub="A person approves every email and records every outcome." />
      <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 24 }}>
        {stages.map(([k, label, color, icon], i) => {
          const d = 15 + i * 12, p = useIn(d);
          return (
            <Card key={k} style={{ opacity: p, transform: `scale(${0.92 + p * 0.08})` }}>
              <Dot color={color} icon={icon} ink={k === "needs_details" || k === "discarded" ? C.ink : "#fff"} size={44} />
              <div style={{ fontSize: 84, fontWeight: 800, lineHeight: 1, marginTop: 18 }}>{countUp(frame, data.pipeline[k], d, 35)}</div>
              <div style={{ fontSize: 24, color: C.muted, fontWeight: 600, marginTop: 12 }}>{label}</div>
            </Card>
          );
        })}
      </div>
      <div style={{ marginTop: 48, fontSize: 30, fontWeight: 700, opacity: useIn(100) }}>
        “Approve and record” puts an email in the mock outbox. <span style={{ color: C.pink }}>Nothing is ever delivered.</span>
      </div>
    </Page>
  );
};

const Close = () => {
  const lines = ["A person approves every message.", "Anyone who said stop stays stopped.",
                 "Terms and data questions go to the Executive Director.", "About 5 cents a run. Open source, for QWELL."];
  return (
    <Page len={S.close}>
      <AbsoluteFill style={{ justifyContent: "center", padding: "0 110px" }}>
        {lines.map((l, i) => {
          const p = useIn(5 + i * 14);
          return (
            <div key={l} style={{ fontSize: 58, fontWeight: 800, lineHeight: 1.35, opacity: p, transform: `translateX(${(1 - p) * -40}px)`,
                                  color: i === lines.length - 1 ? C.pink : C.ink }}>{l}</div>
          );
        })}
      </AbsoluteFill>
    </Page>
  );
};

export const QwellDashboard = () => {
  let at = 0;
  const seq = (len, El) => { const s = <Sequence key={at} from={at} durationInFrames={len}><El /></Sequence>; at += len; return s; };
  return (
    <AbsoluteFill style={{ background: C.surface }}>
      {seq(S.title, Title)}
      {seq(S.tiles, Tiles)}
      {seq(S.bars, Bars)}
      {seq(S.cases, Cases)}
      {seq(S.pipeline, Pipeline)}
      {seq(S.close, Close)}
    </AbsoluteFill>
  );
};
