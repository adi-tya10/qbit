import { createRoot } from "react-dom/client";
import { lazy, Suspense, useState } from "react";
import { api, Brand } from "./shared";
import { ArrowRight, Plus } from "lucide-react";
import "./style.css";
const Reports = lazy(() => import("./Reports")),
  Studio = lazy(() => import("./Studio")),
  Live = lazy(() => import("./Live"));
function Join() {
  const [pin, P] = useState(
      new URLSearchParams(location.search)
        .get("pin")
        ?.replace(/\D/g, "")
        .slice(0, 6) || "",
    ),
    [step, S] = useState(pin.length === 6),
    [name, N] = useState(""),
    [error, E] = useState(""),
    [busy, B] = useState(false);
  return (
    <main className="wrap">
      <header>
        <Brand />
        <a className="btn" href="/studio">
          <Plus size={16} strokeWidth={1.75} />
          Create quiz
        </a>
      </header>
      <div className="join">
        <section className="pitch">
          <div className="pitch-brand">
            <img
              src="/assets/qbit-logo.png"
              alt="Qbit"
              className="hero-logo"
            />
          </div>
          <h1>Host live quizzes everyone can join in seconds</h1>
          <p>
            Create a quiz in Qbit Studio, share the room QR code, and run fast
            timed rounds with live scores and a five-second leaderboard.
          </p>
          <div className="pitch-meta">
            <div>
              <strong className="num">01</strong>
              <span>Create quiz in Studio</span>
            </div>
            <div>
              <strong className="num">02</strong>
              <span>Share lobby QR code</span>
            </div>
            <div>
              <strong className="num">03</strong>
              <span>Live score & 5s board</span>
            </div>
          </div>
        </section>
        <form
          className="panel stack join-card"
          onSubmit={async (e) => {
            e.preventDefault();
            if (!step) {
              S(true);
              return;
            }
            B(true);
            E("");
            try {
              const g = await api("/join", { name: name.trim(), pin });
              localStorage.setItem("buzz:" + g.id, g.token);
              location.assign("/play/" + g.id);
            } catch (e: any) {
              E(e.message);
              B(false);
            }
          }}
        >
          {!step ? (
            <>
              <div className="stack-xs">
                <span className="meta">Join session</span>
                <h2>Enter room PIN</h2>
              </div>
              <input
                className="pin num"
                aria-label="Game PIN"
                inputMode="numeric"
                pattern="[0-9]{6}"
                required
                placeholder="000000"
                value={pin}
                onChange={(e) =>
                  P(e.target.value.replace(/\D/g, "").slice(0, 6))
                }
              />
              <button className="primary">
                Continue
                <ArrowRight size={16} strokeWidth={1.75} />
              </button>
              <p className="hint">Or scan the QR code on the host screen.</p>
            </>
          ) : (
            <>
              <div className="row between">
                <span className="meta num">PIN {pin}</span>
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => {
                    S(false);
                    E("");
                  }}
                >
                  Change PIN
                </button>
              </div>
              <div className="stack-xs">
                <h2>Enter your name</h2>
                <p className="hint">This name appears in the lobby and leaderboard.</p>
              </div>
              <input
                required
                aria-label="Your name"
                autoComplete="off"
                autoFocus
                maxLength={24}
                placeholder="Full name or handle"
                value={name}
                onChange={(e) => N(e.target.value)}
              />
              {error && (
                <p role="alert" className="error">
                  {error}
                </p>
              )}
              <button className="primary" disabled={busy || !name.trim()}>
                {busy ? "Joining" : "Join session"}
                <ArrowRight size={16} strokeWidth={1.75} />
              </button>
            </>
          )}
        </form>
      </div>
    </main>
  );
}
const [, route, id] = location.pathname.split("/");
createRoot(document.getElementById("root")!).render(
  <Suspense
    fallback={
      <main className="wrap">
        <Brand />
      </main>
    }
  >
    {route === "reports" ? (
      <Reports id={id} />
    ) : route === "studio" ? (
      <Studio />
    ) : route === "play" || route === "host" ? (
      <Live id={id} host={route === "host"} />
    ) : (
      <Join />
    )}
  </Suspense>,
);
