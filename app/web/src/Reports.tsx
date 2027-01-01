import { useEffect, useState } from "react";
import { Brand, api, Shape } from "./shared";
import { ArrowLeft, Download, Trash2 } from "lucide-react";
export default function Reports({ id }: { id: string }) {
  const [data, D] = useState<any>(null),
    [query, Q] = useState(""),
    [sort, S] = useState("rank"),
    [error, E] = useState("");
  const hardest =
    data && id
      ? data.questions.reduce(
          (a: number, q: any) => Math.min(a, q.accuracy),
          100,
        )
      : 0;
  useEffect(() => {
    api(id ? "/reports/" + id : "/games")
      .then(D)
      .catch((e) => E(e.message));
  }, [id]);
  const matches = (x: string) => x.toLowerCase().includes(query.toLowerCase());
  const sorted =
    data && id
      ? [...data.players]
          .filter((p) => matches(p.name))
          .sort((a, b) =>
            sort === "name"
              ? a.name.localeCompare(b.name)
              : ["hits", "wrong", "missed"].includes(sort)
                ? b[sort] - a[sort]
                : a[sort] - b[sort],
          )
      : [];
  return (
    <main className="wrap stack">
      <header>
        <Brand />
        <a href={id ? "/reports" : "/studio"} className="btn">
          <ArrowLeft size={16} strokeWidth={1.75} />
          {id ? "Back to history" : "Back to studio"}
        </a>
        {id && (
          <a className="btn btn-ghost" href="/studio">
            Studio
          </a>
        )}
      </header>
      {error && <p className="error">{error}</p>}
      <div className="row">
        <h1 className="mr-auto">{id ? data?.title : "Game history"}</h1>
        {id && (
          <a className="btn primary" href={"/api/reports/" + id + "/csv"}>
            <Download />
            Export CSV
          </a>
        )}
      </div>
      <div className="row">
        <input
          type="search"
          className="flex-1"
          aria-label="Search"
          placeholder={id ? "Find a player" : "Search quiz title"}
          value={query}
          onChange={(e) => Q(e.target.value)}
        />
        <select
          className="btn"
          value={sort}
          aria-label="Sort by"
          onChange={(e) => S(e.target.value)}
        >
          {(id
            ? ["rank", "name", "elapsed", "hits", "wrong", "missed"]
            : ["newest", "oldest", "title"]
          ).map((k) => (
            <option key={k} value={k}>
              {k}
            </option>
          ))}
        </select>
      </div>
      {data && !id && (
        <>
          {data.length === 0 && <p>No games hosted yet.</p>}
          {data
            .filter((g: any) => matches(g.title) && g.phase !== "cancelled")
            .sort((a: any, b: any) =>
              sort === "title"
                ? a.title.localeCompare(b.title)
                : (sort === "oldest" ? 1 : -1) *
                  a.created.localeCompare(b.created),
            )
            .map((g: any) => (
              <div className="panel row between" key={g.id}>
                <a
                  className="row between flex-1"
                  style={{ textDecoration: "none", color: "inherit", minWidth: 0 }}
                  href={(g.phase === "podium" ? "/reports/" : "/host/") + g.id}
                >
                  <div className="mr-auto">
                    <h2>{g.title}</h2>
                    <p>
                      {new Date(g.created).toLocaleString()} · {g.players} players
                    </p>
                  </div>
                  <small>{g.phase === "podium" ? "Report" : "Resume"}</small>
                </a>
                <button
                  className="icon-btn"
                  aria-label={"Delete " + g.title}
                  title="Delete game"
                  onClick={async () => {
                    if (!confirm("Delete this game from history?")) return;
                    try {
                      await api("/games/" + g.id, undefined, "DELETE");
                      D((prev: any[]) => prev.filter((x) => x.id !== g.id));
                    } catch (e: any) {
                      E(e.message);
                    }
                  }}
                >
                  <Trash2 size={16} strokeWidth={1.75} />
                </button>
              </div>
            ))}
        </>
      )}
      {data && id && (
        <>
          <h2>Players · {sorted.length}</h2>
          {sorted.map((p) => (
            <details className="panel" key={p.id}>
              <summary>
                <div className="row">
                  <b className="num">#{p.rank}</b>
                  <h2 className="mr-auto">{p.name}</h2>
                  <b className="num">{p.total} pts</b>
                </div>
                <p>
                  {p.hits} correct · {p.wrong} wrong · {p.missed} unanswered ·{" "}
                  {(p.elapsed / 1000).toFixed(3)}s
                </p>
              </summary>
              {p.answers.map((a: any, i: number) => (
                <div key={i} className="detail">
                  <b>
                    {i + 1}. {data.questions[i].text}
                  </b>
                  <p>
                    {a
                      ? (a.correct ? "Correct" : "Wrong") +
                        " · " +
                        String.fromCharCode(65 + a.choice) +
                        " — " +
                        data.questions[i].options[a.choice] +
                        " · " +
                        a.points +
                        " marks · " +
                        a.ms +
                        " ms"
                      : "Unanswered · 0 marks"}
                  </p>
                </div>
              ))}
            </details>
          ))}
          <h2>Question analysis</h2>
          {data.questions.map((q: any, i: number) => (
            <div key={i} className="panel stack">
              <div className="row">
                <small className="num">{q.accuracy}% correct</small>
                {q.accuracy === hardest && <b>Hardest</b>}
                <p>{q.missed} unanswered</p>
              </div>
              <h2>
                {i + 1}. {q.text}
              </h2>
              {q.options.map((x: string, j: number) => (
                <div key={j} className="row">
                  <span className={"mini c" + j}>
                    <Shape i={j} />
                  </span>
                  <span className="flex-1">
                    {x} {q.correct.includes(j) && "✓"}
                  </span>
                  <div className="bar">
                    <b
                      style={{
                        width: (100 * q.dist[j]) / data.players.length + "%",
                      }}
                    />
                  </div>
                  {q.dist[j]}
                </div>
              ))}
            </div>
          ))}
        </>
      )}
    </main>
  );
}
