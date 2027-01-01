import { useState, useEffect, useRef } from "react";
import {
  Copy,
  Trash2,
  Play,
  Eye,
  ArrowUp,
  ArrowDown,
  Plus,
  GripVertical,
  ChartColumn,
  ImagePlus,
  Check,
  ArrowLeft,
} from "lucide-react";
import { api, Brand, Draft, Quiz, Question, Prompt, Shape } from "./shared";
const blank = (): Question => ({
  text: "",
  options: ["", "", "", ""],
  correct: [],
  seconds: 15,
  marks: 100,
  image: null,
});
const empty = (): Draft => ({ title: "", speed: false, questions: [blank()] });
function invalid(q: Question) {
  return (
    !q.text.trim() ||
    q.options.some((x) => !x.trim()) ||
    !q.correct.length ||
    !Number.isInteger(q.seconds) ||
    q.seconds < 1 ||
    q.seconds > 600 ||
    !Number.isInteger(q.marks) ||
    q.marks < 1 ||
    q.marks > 1000000
  );
}
export default function Studio() {
  const [ready, R] = useState(false),
    [list, L] = useState<Quiz[]>([]),
    [error, E] = useState(""),
    [edit, D] = useState<Quiz | null | false>(false),
    [games, G] = useState<any[]>([]);
  async function refresh() {
    try {
      await api("/account");
      L(await api("/quizzes"));
      G(await api("/games"));
      R(true);
    } catch (e: any) {
      E(e.message);
    }
  }
  useEffect(() => {
    refresh();
  }, []);
  async function action(fn: () => Promise<unknown>) {
    E("");
    try {
      await fn();
      await refresh();
    } catch (e: any) {
      E(e.message);
    }
  }
  if (edit !== false)
    return (
      <Editor
        quiz={edit}
        close={() => {
          D(false);
          refresh();
        }}
      />
    );
  return (
    <main className="wrap">
      <header>
        <Brand />
        <a className="btn btn-ghost" href="/">
          <ArrowLeft size={16} strokeWidth={1.75} />
          Home
        </a>
        <a className="btn" href="/reports">
          <ChartColumn size={16} strokeWidth={1.75} />
          Reports
        </a>
      </header>
      {error && <p className="error">{error}</p>}
      {ready && (
        <>
          <div className="hero">
            <div className="stack-xs">
              <span className="meta">Host studio</span>
              <h1>Quizzes</h1>
            </div>
            <button className="primary" onClick={() => D(null)}>
              <Plus size={16} strokeWidth={1.75} />
              New quiz
            </button>
          </div>
          {games
            .filter((g) => !["podium", "cancelled"].includes(g.phase))
            .map((g) => (
              <a key={g.id} href={"/host/" + g.id} className="row panel mb-3">
                <span className="meta num">Live · {g.pin}</span>
                <span>{g.title}</span>
                <b className="ml-auto">Resume</b>
              </a>
            ))}
          {!list.length && (
            <div className="panel empty-state">
              <h2>No quizzes yet</h2>
              <p>Create a quiz, then publish it to share a joining QR code.</p>
            </div>
          )}
          <div className="quiz-grid">
            {list.map((q) => (
              <article key={q.id} className="panel stack quiz-card">
                <div className="row between">
                  <span className="meta num">{q.questions.length} questions</span>
                  <span className="meta">
                    {q.speed ? "Speed bonus" : "Standard"}
                  </span>
                </div>
                <h2>{q.title}</h2>
                <p className="num hint">
                  {q.questions.reduce((a, x) => a + x.marks, 0)} total points
                </p>
                <div className="row">
                  <button className="flex-1" onClick={() => D(q)}>
                    Edit
                  </button>
                  <button
                    className="icon-btn"
                    aria-label="Duplicate"
                    onClick={() =>
                      action(() =>
                        api("/quizzes", {
                          title: q.title.slice(0, 92) + " (copy)",
                          speed: q.speed,
                          questions: q.questions,
                        }),
                      )
                    }
                  >
                    <Copy size={16} strokeWidth={1.75} />
                  </button>
                  <button
                    className="icon-btn"
                    aria-label="Delete"
                    onClick={() =>
                      confirm("Delete this quiz? Past results will stay.") &&
                      action(() => api("/quizzes/" + q.id, undefined, "DELETE"))
                    }
                  >
                    <Trash2 size={16} strokeWidth={1.75} />
                  </button>
                </div>
                <button
                  className="primary"
                  onClick={() =>
                    action(async () => {
                      const g = await api("/games", { quiz: q.id });
                      location.assign("/host/" + g.id);
                    })
                  }
                >
                  <Play size={15} strokeWidth={1.75} fill="currentColor" />
                  Start hosting
                </button>
              </article>
            ))}
          </div>
        </>
      )}
    </main>
  );
}
function Editor({ quiz, close }: { quiz: Quiz | null; close: () => void }) {
  const [data, set] = useState<Draft>(() =>
    quiz
      ? { title: quiz.title, speed: quiz.speed, questions: quiz.questions }
      : empty(),
  );
  const [idx, I] = useState(0),
    [preview, P] = useState(false),
    [status, S] = useState(""),
    [busy, B] = useState(false),
    [retry, R] = useState(0);
  const drag = useRef(0),
    saved = useRef(quiz),
    sending = useRef(false),
    last = useRef<Draft | null>(quiz ? data : null),
    latest = useRef(data);
  latest.current = data;
  const qs = data.questions,
    q = qs[idx],
    bad = qs.findIndex(invalid);
  const warning = !data.title.trim()
    ? "Give your quiz a title"
    : bad >= 0
      ? "Complete question " + (bad + 1) + " and mark a correct option"
      : "";
  useEffect(() => {
    const before = (e: BeforeUnloadEvent) => {
      if (last.current !== latest.current) e.preventDefault();
    };
    window.addEventListener("beforeunload", before);
    return () => window.removeEventListener("beforeunload", before);
  }, []);
  useEffect(() => {
    if (last.current === data || warning) return;
    S("Saving…");
    const timer = setTimeout(async () => {
      if (sending.current) return;
      sending.current = true;
      try {
        const old = saved.current;
        saved.current = old
          ? await api(
              "/quizzes/" + old.id,
              { ...data, version: old.version },
              "PUT",
            )
          : await api("/quizzes", data);
        last.current = data;
        S("Saved ✓");
      } catch (e: any) {
        S(e.message);
      } finally {
        sending.current = false;
        if (latest.current !== data) R((n) => n + 1);
      }
    }, 500);
    return () => clearTimeout(timer);
  }, [data, retry]);
  function change(p: Partial<Question>) {
    set({
      ...data,
      questions: qs.map((x, i) => (i === idx ? { ...x, ...p } : x)),
    });
  }
  function move(from: number, to: number) {
    if (to < 0 || to >= qs.length) return;
    const arr = [...qs];
    arr.splice(to, 0, ...arr.splice(from, 1));
    set({ ...data, questions: arr });
    I(to);
  }
  const nav = (
    <div className="row">
      <button disabled={!idx} onClick={() => I(idx - 1)}>
        ←
      </button>
      {idx + 1} / {qs.length}
      <button disabled={idx + 1 === qs.length} onClick={() => I(idx + 1)}>
        →
      </button>
    </div>
  );
  if (preview)
    return (
      <main className="wrap stage-preview">
        <header>
          {nav}
          <button onClick={() => P(false)}>Exit preview</button>
        </header>
        <Prompt q={q} />
      </main>
    );
  return (
    <main className="wrap">
      <header className="editor-header">
        <div className="editor-header-left">
          <button
            className="btn-ghost"
            onClick={() => {
              if (last.current === data || confirm("Discard unsaved changes?"))
                close();
            }}
          >
            <ArrowLeft size={16} strokeWidth={1.75} />
            Back
          </button>
          <Brand />
        </div>
        <span className="editor-status">{warning || status || "Saved ✓"}</span>
        <div className="editor-header-actions">
          {status && status !== "Saving…" && status !== "Saved ✓" && (
            <button onClick={() => R((n) => n + 1)}>Retry</button>
          )}
          <button disabled={!!warning} onClick={() => P(true)}>
            <Eye size={16} strokeWidth={1.75} />
            Preview
          </button>
          <button
            className="primary"
            disabled={
              busy || sending.current || (status === "Saving…" && !warning)
            }
            onClick={() => {
              if (last.current === data || confirm("Discard unsaved changes?"))
                close();
            }}
          >
            Done
          </button>
        </div>
      </header>
      <fieldset disabled={busy} className="editor-shell">
        <div className="panel editor-meta">
          <label className="flex-1 min-w-40">
            Quiz title
            <input
              aria-label="Quiz title"
              placeholder="Enter quiz title"
              value={data.title}
              maxLength={100}
              onChange={(e) => set({ ...data, title: e.target.value })}
            />
          </label>
          <label className="toggle-pill">
            <input
              type="checkbox"
              checked={data.speed}
              onChange={(e) => set({ ...data, speed: e.target.checked })}
            />
            Speed bonus
          </label>
        </div>
        <div className="editor">
          <aside className="panel aside-panel">
            <div className="aside-head">
              <span className="meta num">
                {qs.length} {qs.length === 1 ? "question" : "questions"}
              </span>
            </div>
            <div className="aside-list">
              {qs.map((x, i) => (
                <button
                  draggable
                  key={i}
                  className={i === idx ? "active" : ""}
                  onDragStart={(e) => {
                    drag.current = i;
                    e.dataTransfer.effectAllowed = "move";
                    e.dataTransfer.setData(
                      "application/x-buzzerly-question",
                      String(i),
                    );
                  }}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault();
                    if (
                      e.dataTransfer.getData(
                        "application/x-buzzerly-question",
                      ) === String(drag.current)
                    )
                      move(drag.current, i);
                  }}
                  onClick={() => I(i)}
                >
                  <GripVertical size={15} strokeWidth={1.75} />
                  <span className="num q-num">{i + 1}</span>
                  <span className="truncate flex-1 text-left">
                    {x.text || "Untitled"}
                  </span>
                  {invalid(x) && <span className="incomplete-dot" />}
                </button>
              ))}
              <button
                className="primary aside-add"
                onClick={() => {
                  set({ ...data, questions: [...qs, blank()] });
                  I(qs.length);
                }}
              >
                <Plus size={16} strokeWidth={1.75} />
                Add question
              </button>
            </div>
          </aside>
          <div className="panel stack editor-card">
            <div className="row between">
              <h2>Question {idx + 1}</h2>
              <div className="row" style={{ gap: 8 }}>
                <button
                  className="icon-btn"
                  aria-label="Move up"
                  disabled={!idx}
                  onClick={() => move(idx, idx - 1)}
                >
                  <ArrowUp size={16} strokeWidth={1.75} />
                </button>
                <button
                  className="icon-btn"
                  aria-label="Move down"
                  disabled={idx === qs.length - 1}
                  onClick={() => move(idx, idx + 1)}
                >
                  <ArrowDown size={16} strokeWidth={1.75} />
                </button>
                <button
                  className="icon-btn"
                  disabled={qs.length === 1}
                  aria-label="Delete question"
                  onClick={() => {
                    set({ ...data, questions: qs.filter((_, i) => idx !== i) });
                    I(Math.max(0, idx - 1));
                  }}
                >
                  <Trash2 size={16} strokeWidth={1.75} />
                </button>
              </div>
            </div>
            <label>
              Question prompt
              <textarea
                placeholder="Write your question here"
                maxLength={500}
                value={q.text}
                onChange={(e) => change({ text: e.target.value })}
              />
            </label>
            <div className="editor-settings">
              {(["marks", "seconds"] as const).map((k) => (
                <label key={k} className="capitalize">
                  {k === "marks" ? "Points" : "Time (sec)"}
                  <input
                    className="num"
                    type="number"
                    min={1}
                    max={k === "marks" ? 1000000 : 600}
                    value={q[k] || ""}
                    onWheel={(e) => e.currentTarget.blur()}
                    onChange={(e) => change({ [k]: +e.target.value })}
                  />
                </label>
              ))}
              <label className="btn upload-btn">
                <ImagePlus size={16} strokeWidth={1.75} />
                <span>{busy ? "Uploading…" : q.image ? "Replace image" : "Add image"}</span>
                <input
                  className="sr-only"
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={async (e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    B(true);
                    const fd = new FormData();
                    fd.append("file", f);
                    try {
                      change({ image: (await api("/images", fd)).id });
                    } catch (e: any) {
                      alert(e.message);
                    } finally {
                      B(false);
                    }
                  }}
                />
              </label>
              {q.image && (
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => change({ image: null })}
                >
                  <img
                    width="32"
                    height="32"
                    style={{ borderRadius: 6, objectFit: "cover" }}
                    src={"/api/images/" + q.image}
                    alt="Uploaded"
                  />
                  Remove
                </button>
              )}
            </div>
            <div className="stack-xs">
              <span className="meta">Answer options</span>
              <p className="hint">
                Click the colored symbol to mark the correct answer.
              </p>
            </div>
            <div className="option-grid">
              {q.options.map((opt, i) => (
                <div
                  key={i}
                  className={
                    "option-row" + (q.correct.includes(i) ? " is-correct" : "")
                  }
                >
                  <button
                    type="button"
                    aria-label={"Correct " + (i + 1)}
                    aria-pressed={q.correct.includes(i)}
                    className={"opt-badge c" + i}
                    title="Mark as correct answer"
                    onClick={() =>
                      change({
                        correct: q.correct.includes(i)
                          ? q.correct.filter((j) => j !== i)
                          : [...q.correct, i],
                      })
                    }
                  >
                    {q.correct.includes(i) ? (
                      <Check size={18} strokeWidth={2.5} />
                    ) : (
                      <Shape i={i} />
                    )}
                  </button>
                  <input
                    className="opt-input"
                    placeholder={"Option " + (i + 1)}
                    value={opt}
                    maxLength={180}
                    onChange={(e) =>
                      change({
                        options: q.options.map((v, j) =>
                          i === j ? e.target.value : v,
                        ),
                      })
                    }
                  />
                  {q.options.length > 2 && (
                    <button
                      type="button"
                      className="btn-ghost opt-remove"
                      aria-label={"Remove option " + (i + 1)}
                      onClick={() =>
                        change({
                          options: q.options.filter((_, j) => i !== j),
                          correct: q.correct
                            .filter((j) => i !== j)
                            .map((j) => (j > i ? j - 1 : j)),
                        })
                      }
                    >
                      ×
                    </button>
                  )}
                </div>
              ))}
            </div>
            {q.options.length < 4 && (
              <button
                type="button"
                className="btn-ghost"
                style={{ alignSelf: "flex-start" }}
                onClick={() => change({ options: [...q.options, ""] })}
              >
                <Plus size={15} strokeWidth={1.75} />
                Add option
              </button>
            )}
          </div>
        </div>
      </fieldset>
    </main>
  );
}
