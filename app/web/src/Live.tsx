import Finale from "./Finale";
import Round, { beep } from "./Round";
import { useEffect, useState, useRef } from "react";
import { motion, MotionConfig } from "framer-motion";
import { ArrowLeft, Volume2, VolumeX, Lock, Unlock, Copy, Play, X } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { Brand } from "./shared";
export type Player = {
  name: string;
  id: number;
  total: number;
  rank: number;
  delta: number;
};
export default function Live({ host, id }: { host: boolean; id: string }) {
  const [s, S] = useState<any>(null),
    [error, E] = useState(""),
    [online, O] = useState(false),
    [muted, M] = useState(true),
    [copied, C] = useState(false),
    [offset, F] = useState(0);
  const socket = useRef<WebSocket | null>(null),
    music = useRef<HTMLAudioElement | null>(null);
  function send(data: any) {
    if (socket.current?.readyState === 1)
      socket.current.send(JSON.stringify(data));
  }
  useEffect(() => {
    let closed = false,
      timer = 0,
      tries = 0,
      ready = false;
    function connect() {
      const w = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          "/ws/" +
          id,
      );
      socket.current = w;
      w.onopen = () =>
        w.send(
          JSON.stringify(
            host
              ? { type: "host" }
              : { type: "player", token: localStorage.getItem("buzz:" + id) },
          ),
        );
      w.onmessage = (e) => {
        const d = JSON.parse(e.data);
        if (d.type === "error") {
          E(d.message);
          return;
        }
        if (d.type === "pong") {
          F(d.now - (Date.now() + d.at) / 2);
          return;
        }
        if (d.type === "ack") {
          S((prev: any) =>
            prev?.idx === d.idx ? { ...prev, choice: d.choice } : prev,
          );
          return;
        }
        if (!ready) {
          F(d.now - Date.now());
          send({ type: "ping", at: Date.now() });
          ready = true;
        }
        S(d);
        O(true);
        E("");
        tries = 0;
      };
      w.onclose = (e) => {
        O(false);
        ready = false;
        if (closed) return;
        if (e.code === 4403) {
          S(null);
          E(
            host
              ? "Session unavailable."
              : "Player removed or session expired.",
          );
          return;
        }
        timer = window.setTimeout(
          connect,
          Math.min(5000, 400 * 2 ** tries++) + Math.random() * 300,
        );
      };
    }
    connect();
    const pulse = setInterval(
      () => send({ type: "ping", at: Date.now() }),
      8000,
    );
    return () => {
      closed = true;
      socket.current?.close();
      clearTimeout(timer);
      clearInterval(pulse);
    };
  }, [id, host]);
  useEffect(() => {
    if (!music.current) return;
    if (s?.phase !== "lobby" || muted) music.current.pause();
    else {
      music.current.volume = 0.25;
      music.current.play().catch(() => M(true));
    }
  }, [s?.phase, muted]);
  const link = location.origin + "/?pin=" + s?.pin;
  const phonePad = !host && ["question", "board"].includes(s?.phase);
  const hostLive = host && ["question", "reveal"].includes(s?.phase);
  return (
    <MotionConfig reducedMotion="user">
      <main
        className={
          phonePad
            ? "phone-shell"
            : hostLive
              ? "wrap stage stage-live"
              : "wrap stage"
        }
      >
        {!phonePad && (
          <header>
            <Brand />
            {host && (
              <a className="btn btn-ghost" href="/studio">
                <ArrowLeft size={16} strokeWidth={1.75} />
                Studio
              </a>
            )}
            <span className={"status-dot " + (online ? "on" : "")}>
              {online ? "Live" : error ? "Offline" : "Connecting"}
            </span>
            {host && (
              <>
                <audio ref={music} src="/assets/lobby.mp3" preload="none" loop />
                <button
                  className="icon-btn"
                  onClick={() => {
                    if (muted) beep(630);
                    M(!muted);
                  }}
                  aria-label={muted ? "Enable audio" : "Mute audio"}
                >
                  {muted ? (
                    <VolumeX size={16} strokeWidth={1.75} />
                  ) : (
                    <Volume2 size={16} strokeWidth={1.75} />
                  )}
                </button>
              </>
            )}
          </header>
        )}
        {error && (
          <div role="alert" className="error row between">
            <span>{error}</span>
            <a className="btn-link" href={host ? "/studio" : "/"}>
              Return
            </a>
          </div>
        )}
        {s?.phase === "cancelled" && (
          <div className="panel narrow stack">
            <h2>Lobby closed</h2>
            <a className="btn primary" href={host ? "/studio" : "/"}>
              Return to {host ? "studio" : "join"}
            </a>
          </div>
        )}
        {s?.phase === "lobby" &&
          (host ? (
            <div className="stack">
              <div className="lobby panel">
                <div className="qr-frame">
                  <QRCodeSVG id="qr" size={200} marginSize={2} value={link} />
                </div>
                <div className="lobby-center">
                  <span className="meta">Scan QR or enter PIN</span>
                  <h1 className="num">{s.pin}</h1>
                  <div className="row center-row">
                    <a className="btn-link num" href={link} target="_blank">
                      {location.host}
                    </a>
                    <button
                      aria-label="Copy join link"
                      className="btn-ghost"
                      onClick={() => {
                        navigator.clipboard
                          ?.writeText(link)
                          .then(() => {
                            C(true);
                            setTimeout(() => C(false), 1800);
                          })
                          .catch(() => prompt("Copy link", link));
                      }}
                    >
                      <Copy size={15} strokeWidth={1.75} />
                      {copied ? "Copied" : "Copy link"}
                    </button>
                  </div>
                </div>
                <div className="stack lobby-actions">
                  <h2>{s.title}</h2>
                  <button
                    className="primary"
                    disabled={!online || !s.count}
                    onClick={() => send({ type: "start" })}
                  >
                    <Play size={16} strokeWidth={1.75} fill="currentColor" />
                    Start quiz
                  </button>
                  <button
                    onClick={() => send({ type: "lock", locked: !s.locked })}
                  >
                    {s.locked ? (
                      <>
                        <Unlock size={16} strokeWidth={1.75} />
                        Unlock lobby
                      </>
                    ) : (
                      <>
                        <Lock size={16} strokeWidth={1.75} />
                        Lock lobby
                      </>
                    )}
                  </button>
                </div>
              </div>
              <div className="row between">
                <div className="row">
                  <h2>Participants</h2>
                  <span className="meta num">
                    {s.count} / {s.capacity}
                    {s.count === s.capacity ? " · Room full" : ""}
                  </span>
                </div>
                <button
                  className="btn-ghost"
                  onClick={() =>
                    confirm("Close this lobby?") && send({ type: "cancel" })
                  }
                >
                  Cancel game
                </button>
              </div>
              {s.roster.length === 0 ? (
                <div className="panel empty-state">
                  Waiting for participants to scan the QR code and enter their
                  name.
                </div>
              ) : (
                <div className="roster">
                  {s.roster.map((p: Player) => (
                    <motion.button
                      key={p.id}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                      className="player"
                      title={"Remove " + p.name}
                      onClick={() =>
                        confirm("Remove " + p.name + "?") &&
                        send({ type: "remove", player: p.id })
                      }
                    >
                      <span>{p.name}</span>
                      <X size={14} strokeWidth={1.75} />
                    </motion.button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="panel narrow stack items-center">
              <span className="meta">Joined lobby</span>
              <h1>{s.me.name}</h1>
              <p className="hint">Waiting for the host to start the quiz.</p>
            </div>
          ))}
        {s && ["countdown", "question", "reveal"].includes(s.phase) && (
          <Round
            key={s.phase + s.idx}
            {...{ host, send, offset, s, muted, online }}
          />
        )}
        {s && ["board", "podium"].includes(s.phase) && (
          <Finale {...{ s, host, id, send, muted, offset }} />
        )}
      </main>
    </MotionConfig>
  );
}
