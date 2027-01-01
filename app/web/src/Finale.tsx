import { motion, useReducedMotion, AnimatePresence } from "framer-motion";
import { useEffect } from "react";
import { ArrowUp, ArrowDown, Minus, Check, X } from "lucide-react";
import confetti from "canvas-confetti";
import type { Player } from "./Live";
import { beep, playFeedback } from "./Round";
export default function Finale({
  s,
  host,
  id,
  send,
  muted,
}: {
  s: any;
  host: boolean;
  id: string;
  send: (d: any) => void;
  muted: boolean;
  offset: number;
}) {
  const end = s.phase === "podium",
    reduce = useReducedMotion();
  useEffect(() => {
    if (end && !reduce) {
      const t = setTimeout(
        () =>
          confetti({
            particleCount: 90,
            spread: 85,
            origin: { y: 0.56 },
            disableForReducedMotion: true,
          }),
        480,
      );
      return () => clearTimeout(t);
    }
  }, [end, reduce]);
  useEffect(() => {
    if (!muted && host) beep(end ? 1000 : 540);
  }, [end]);
  useEffect(() => {
    if (!host && !end && typeof s.correct === "boolean") {
      playFeedback(s.correct);
    }
  }, [host, end, s.idx, s.correct]);
  const top: Player[] = (s.top || []).slice(0, 5);
  if (!host && !end) {
    const state =
      s.correct === true ? "right" : s.correct === false ? "wrong" : "missed";
    return (
      <motion.section
        className={"phone-result " + state}
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
      >
        <div className="qpad-top">
          <img src="/assets/qbit-logo.png" alt="Qbit" className="qpad-logo" />
        </div>
        <motion.div
          className="phone-result-body"
          initial={{ scale: 0.92, y: 12 }}
          animate={{ scale: 1, y: 0 }}
          transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
        >
          <div className={"result-icon " + state}>
            {state === "right" ? (
              <Check size={40} strokeWidth={2.8} />
            ) : state === "wrong" ? (
              <X size={40} strokeWidth={2.8} />
            ) : (
              <Minus size={36} strokeWidth={2.5} />
            )}
          </div>
          <h1 className="result-title">
            {state === "right"
              ? "Correct"
              : state === "wrong"
                ? "Incorrect"
                : "Time up"}
          </h1>
          <b className="earned score-num num">
            {state === "right" ? `+${s.earned}` : "+0"}
          </b>
          <div className="result-score num">
            <span>Total {s.me.total}</span>
            <span>·</span>
            <span>Rank #{s.me.rank}</span>
          </div>
        </motion.div>
      </motion.section>
    );
  }
  return (
    <motion.section
      className="finale stack"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
    >
      <div className="stack-xs" style={{ alignItems: "center" }}>
        <span className="eyebrow">
          {end ? "Final standings" : "After question " + (s.idx + 1)}
        </span>
        <h1>{end ? "Top three" : "Top 5 leaderboard"}</h1>
      </div>
      {end ? (
        <div className="podium">
          {[1, 0, 2].map((i) => {
            const p = top[i];
            return (
              p && (
                <motion.div
                  key={p.id}
                  className={"step place" + i}
                  initial={{ opacity: 0, y: 28 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{
                    delay: i === 0 ? 0.26 : i === 1 ? 0.14 : 0.04,
                    duration: 0.45,
                    ease: [0.22, 1, 0.36, 1],
                  }}
                >
                  <strong>{p.name}</strong>
                  <span className="num">{p.total} pts</span>
                  <div className="num">{i + 1}</div>
                </motion.div>
              )
            );
          })}
        </div>
      ) : (
        <div className="board-list">
          <AnimatePresence initial={true}>
            {top.map((p, i) => (
              <motion.div
                layout
                key={p.id}
                initial={{
                  opacity: 0,
                  y: p.delta > 0 ? 28 : p.delta < 0 ? -28 : 16,
                  scale: 0.98,
                }}
                animate={{
                  opacity: 1,
                  y: 0,
                  scale: 1,
                }}
                exit={{ opacity: 0, y: -16, scale: 0.98 }}
                transition={{
                  layout: {
                    type: "spring",
                    stiffness: 320,
                    damping: 28,
                    mass: 0.85,
                  },
                  opacity: { duration: 0.28, delay: i * 0.05 },
                  y: { duration: 0.4, delay: i * 0.05, ease: [0.22, 1, 0.36, 1] },
                  scale: { duration: 0.3, delay: i * 0.05 },
                }}
                className={"rankrow " + (p.rank === 1 ? "lead" : "")}
              >
                <span className={"rank-badge num rank-" + p.rank}>
                  {p.rank}
                </span>
                <strong>{p.name}</strong>
                <span
                  className={
                    "delta num " +
                    (p.delta > 0 ? "up" : p.delta < 0 ? "down" : "flat")
                  }
                  aria-label={
                    p.delta > 0
                      ? `Moved up ${p.delta}`
                      : p.delta < 0
                        ? `Moved down ${Math.abs(p.delta)}`
                        : "No change"
                  }
                >
                  {p.delta > 0 ? (
                    <>
                      <ArrowUp size={14} strokeWidth={2.5} />
                      {p.delta}
                    </>
                  ) : p.delta < 0 ? (
                    <>
                      <ArrowDown size={14} strokeWidth={2.5} />
                      {Math.abs(p.delta)}
                    </>
                  ) : (
                    <Minus size={14} strokeWidth={2} />
                  )}
                </span>
                <b className="rank-score num">{p.total}</b>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      )}
      {host && !end && (
        <div style={{ marginTop: 8 }}>
          <button
            className="primary"
            onClick={() => send({ type: "next", idx: s.idx })}
          >
            {s.idx + 1 === s.size ? "Show final standings" : "Next question"}
          </button>
        </div>
      )}
      {end && (
        <div style={{ marginTop: 8 }}>
          <a className="btn primary" href={host ? "/reports/" + id : "/"}>
            {host ? "View report" : "Play again"}
          </a>
        </div>
      )}
    </motion.section>
  );
}
