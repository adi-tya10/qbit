import { Triangle, Diamond, Circle, Square } from "lucide-react";
export type Question = {
  text: string;
  options: string[];
  correct: number[];
  marks: number;
  seconds: number;
  image: string | null;
};
export type Draft = { title: string; speed: boolean; questions: Question[] };
export type Quiz = Draft & { id: number; version: number; updated: string };
let csrf = "";
function cookieCsrf() {
  const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}
export async function api<T = any>(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET") {
    if (!csrf) csrf = cookieCsrf();
    if (!csrf) await api("/account");
    headers["X-CSRFToken"] = csrf;
    if (!(body instanceof FormData))
      headers["Content-Type"] = "application/json";
  }
  const r = await fetch("/api" + path, {
    method,
    headers,
    body: body instanceof FormData ? body : JSON.stringify(body),
  });
  const d = await r
    .json()
    .catch(() => ({ error: "Request failed. Refresh and try again." }));
  if (!r.ok) throw Error(d.error || "Request failed");
  if (d.csrf) csrf = d.csrf;
  return d;
}
export const Brand = ({ compact = false }: { compact?: boolean }) => (
  <a href="/" className={"brand" + (compact ? " compact" : "")} aria-label="Qbit">
    <img src="/assets/qbit-logo.png" alt="Qbit" className="brand-logo" />
  </a>
);
export const shapes = ["Triangle", "Diamond", "Circle", "Square"];
export function Shape({ i }: { i: number }) {
  const Icon = [Triangle, Diamond, Circle, Square][i] || Square;
  return (
    <span className="sym" aria-label={shapes[i]}>
      <Icon size={22} strokeWidth={1.75} fill="currentColor" />
    </span>
  );
}
export function Prompt({
  q,
  reveal = false,
  dist,
}: {
  q: Question;
  reveal?: boolean;
  dist?: number[];
}) {
  const lines = q.text.split("\n").length;
  const len = q.text.length;
  const headingSize =
    lines >= 6 || len > 190
      ? "clamp(15px, 1.85vw, 22px)"
      : lines >= 4 || len > 120
        ? "clamp(18px, 2.25vw, 28px)"
        : lines >= 2 || len > 65
          ? "clamp(21px, 2.75vw, 34px)"
          : "clamp(24px, 3.2vw, 40px)";
  return (
    <div className="prompt">
      <div className="prompt-head">
        <h1 style={{ fontSize: headingSize, lineHeight: lines >= 4 ? 1.25 : 1.18 }}>
          {q.text}
        </h1>
        {q.image && (
          <img
            className="questionPic"
            alt="Question illustration"
            src={"/api/images/" + q.image}
          />
        )}
      </div>
      <div className="answers">
        {q.options.map((x, i) => (
          <div
            key={i}
            className={
              "tile c" +
              i +
              (reveal ? (q.correct.includes(i) ? " winner" : " faded") : "")
            }
          >
            <Shape i={i} />
            <span className="flex-1">{x}</span>
            {reveal && q.correct.includes(i) && (
              <span className="correct-tag">Correct</span>
            )}
            {dist && (
              <>
                <b className="num">{dist[i]}</b>
                <em
                  style={{
                    width: (100 * dist[i]) / Math.max(1, ...dist) + "%",
                  }}
                />
              </>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
