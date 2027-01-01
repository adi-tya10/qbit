import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Lock } from "lucide-react";
import { Shape, shapes, Prompt } from "./shared";
let ctx: AudioContext | undefined;
export function playFeedback(correct: boolean) {
  try {
    ctx ??= new AudioContext();
    ctx.resume();
    const t = ctx.currentTime;
    const notes = correct ? [523.25, 659.25] : [260, 195];
    notes.forEach((freq, i) => {
      if (!ctx) return;
      const osc = ctx.createOscillator(),
        vol = ctx.createGain();
      osc.type = correct ? "sine" : "triangle";
      osc.frequency.setValueAtTime(freq, t + i * 0.1);
      vol.gain.setValueAtTime(0.08, t + i * 0.1);
      vol.gain.exponentialRampToValueAtTime(0.001, t + i * 0.1 + 0.22);
      osc.connect(vol).connect(ctx.destination);
      osc.start(t + i * 0.1);
      osc.stop(t + i * 0.1 + 0.24);
    });
  } catch {}
}
export function beep(hz: number) {
  try {
    ctx ??= new AudioContext();
    ctx.resume();
    const osc = ctx.createOscillator(),
      vol = ctx.createGain();
    osc.frequency.value = hz;
    osc.frequency.exponentialRampToValueAtTime(
      hz * 1.14,
      ctx.currentTime + 0.12,
    );
    vol.gain.value = 0.06;
    vol.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.22);
    osc.connect(vol).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.23);
  } catch {}
}
export default function Round({
  s,
  host,
  send,
  offset,
  muted,
  online,
}: {
  s: any;
  host: boolean;
  send: (d: any) => void;
  offset: number;
  muted: boolean;
  online: boolean;
}) {
  const [clock, C] = useState(Date.now()),
    [sent, A] = useState(false);
  const remaining = Math.max(0, s.deadline - clock - offset);
  const sec =
    s.phase === "countdown"
      ? Math.max(0, Math.min(5, Math.ceil((remaining - 250) / 1000)))
      : Math.ceil(remaining / 1000);
  useEffect(() => {
    if (s.deadline) {
      const t = setInterval(() => C(Date.now()), 50);
      return () => clearInterval(t);
    }
  }, [s.deadline]);
  useEffect(() => {
    if (!muted && host) {
      if (s.phase === "countdown") beep(sec ? 425 : 900);
      if (s.phase === "reveal") beep(770);
      if (s.phase === "question" && sec <= 3 && sec > 0) beep(320);
    }
  }, [sec, muted, s.phase]);
  useEffect(() => {
    if (!online) A(false);
  }, [online]);
  useEffect(() => {
    if (sent && s.choice == null) {
      const t = setTimeout(() => A(false), 2000);
      return () => clearTimeout(t);
    }
  }, [sent, s.choice]);
  if (s.phase === "countdown")
    return (
      <div className="center">
        <span className="meta">Starting round</span>
        <motion.div
          className="count num"
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
          key={sec}
        >
          {sec}
        </motion.div>
      </div>
    );
  const reveal = s.phase === "reveal";
  if (!host && reveal)
    return (
      <motion.div
        className="panel narrow stack items-center"
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
      >
        <span className="meta num">Question {s.idx + 1}</span>
        <h1>
          {s.correct == null
            ? "Time expired"
            : s.correct
              ? "Correct"
              : "Incorrect"}
        </h1>
        <b className={"earned num " + (s.correct ? "good" : "muted-text")}>
          +{s.earned}
        </b>
        <p className="num">
          {s.me.total} pts · Rank #{s.me.rank}
        </p>
      </motion.div>
    );
  if (!host && s.phase === "question" && !(sent || s.choice != null)) {
    const count = Math.max(0, Number(s.options) || 0);
    return (
      <section className="qpad">
        <div className="qpad-top">
          <img src="/assets/qbit-logo.png" alt="Qbit" className="qpad-logo" />
        </div>
        <div className="qpad-meta">
          <span className="num">PIN: {s.pin || "------"}</span>
          <span className="num">
            {s.idx + 1} of {s.size}
          </span>
        </div>
        {s.deadline && (
          <div className="rail qpad-rail">
            <div
              style={{
                transform: `scaleX(${Math.min(1, remaining / Math.max(1, s.deadline - s.started))})`,
              }}
            />
          </div>
        )}
        <div className={"qpad-grid n" + (count || 4)}>
          {count > 0 ? (
            Array.from({ length: count }, (_, i) => (
              <button
                key={i}
                type="button"
                aria-label={shapes[i]}
                disabled={!online || sent || s.choice != null}
                className={"c" + i + " qpad-tile"}
                onClick={() => {
                  if (sent || s.choice != null) return;
                  A(true);
                  send({ type: "answer", idx: s.idx, choice: i });
                }}
              >
                <Shape i={i} />
              </button>
            ))
          ) : (
            <div className="center" style={{ gridColumn: "1 / -1" }}>
              <p className="hint">Loading options…</p>
            </div>
          )}
        </div>
        <div className="qpad-bottom">
          <span className="meta num">{sec}s</span>
          <span className="qpad-score num">{s.me?.total ?? 0}</span>
        </div>
      </section>
    );
  }
  if (!host && (sent || s.choice != null)) {
    return (
      <section className="qpad qpad-locked-screen">
        <div className="qpad-top">
          <img src="/assets/qbit-logo.png" alt="Qbit" className="qpad-logo" />
        </div>
        <div className="locked-bare stack items-center">
          <span className="meta row">
            <Lock size={14} strokeWidth={1.75} />
            Answer locked
          </span>
          {s.choice != null && (
            <div className={"locked-sym c" + s.choice}>
              <Shape i={s.choice} />
            </div>
          )}
          <p className="hint num">Waiting for timer ({sec}s)</p>
        </div>
      </section>
    );
  }
  return (
    <motion.section
      className={host ? "host-round" : ""}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
    >
      {host ? (
        <div className="row between round-bar">
          <span className="meta num">
            Question {s.idx + 1} of {s.size}
          </span>
          <span className="meta num">
            {s.answered} / {s.count} answered
          </span>
          {reveal ? (
            <button
              className="primary"
              onClick={() => send({ type: "board", idx: s.idx })}
            >
              Leaderboard
            </button>
          ) : (
            <b className="timer num">{sec}</b>
          )}
        </div>
      ) : (
        <div className="row between round-bar">
          <span className="meta num">
            Question {s.idx + 1} of {s.size}
          </span>
          <b className="timer num">{sec}</b>
        </div>
      )}
      {!reveal && s.deadline && (
        <div className="rail">
          <div
            style={{
              transform: `scaleX(${Math.min(1, remaining / Math.max(1, s.deadline - s.started))})`,
            }}
          />
        </div>
      )}
      {host ? (
        <Prompt q={s.q} reveal={reveal} dist={s.dist} />
      ) : (
        <div className="buzzer-wrap">
          <div className={"buzzer-square n" + s.options}>
            {Array.from({ length: s.options }, (_, i) => (
              <button
                key={i}
                aria-label={shapes[i]}
                disabled={!online || !remaining || sent || s.choice != null}
                className={"c" + i + " buzzer-cell"}
                onClick={() => {
                  if (sent || s.choice != null) return;
                  A(true);
                  send({ type: "answer", idx: s.idx, choice: i });
                }}
              >
                <Shape i={i} />
              </button>
            ))}
          </div>
        </div>
      )}
    </motion.section>
  );
}
