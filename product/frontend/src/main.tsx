import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Aperture,
  ArrowRight,
  Search,
  Bookmark,
  Download,
  ShieldCheck,
  Info,
  Layers,
  Plus,
  X,
} from "lucide-react";
import {
  api,
  download,
  locator,
  type Hit,
  type Context,
  type Collection,
  type Results,
  type Filters,
} from "./api";
import { Viewer } from "./Viewer";
import { Library } from "./Library";
import "./style.css";

function App() {
  const [unavailable, setUnavailable] = useState(0);
  const [stopping, setStopping] = useState(false);
  const [all, list] = useState<Collection[]>([]),
    [c, current] = useState<Collection | null>(null);
  const [loading, lock] = useState(true),
    [error, fail] = useState(""),
    [progress, report] = useState("");
  const [saved, tab] = useState(false),
    [hit, select] = useState<Hit | null>(null),
    [context, view] = useState<Context | null>(null);
  const [results, show] = useState<Results | null>(null),
    [chosen, check] = useState<string[]>([]);
  const [filters, remember] = useState<Filters | null>(null),
    [searching, spin] = useState(false);
  const [modal, mode] = useState(""),
    dialog = useRef<HTMLDialogElement>(null),
    serial = useRef(0);
  const base = c ? "/" + c.id : "";
  const indexing = !!c && ["queued", "indexing"].includes(c.status);
  const ready = c && ["ready", "partial"].includes(c.status);
  const busy = loading || indexing;
  useEffect(() => {
    if (!indexing) setStopping(false);
  }, [indexing]);
  const mark = c?.bookmarks.find(
    (b) => b.chunk_id === hit?.chunk_id && b.revision === hit?.revision,
  );
  function close() {
    serial.current++;
    select(null);
    view(null);
  }
  function reset() {
    show(null);
    close();
    check([]);
    tab(false);
  }
  async function refresh(id = c?.id) {
    const health = await fetch("/api/health").catch(() => null);
    if (health?.ok) setUnavailable((await health.json()).unavailable);
    const a = await api<Collection[]>();
    list(a);
    const active = a.find((v) => v.id === id) || a[0];
    current(active ? await api<Collection>("/" + active.id) : null);
  }
  async function work(fn: () => Promise<void>) {
    lock(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      lock(false);
      report("");
      spin(false);
    }
  }
  useEffect(() => {
    void work(() => refresh());
  }, []);
  useEffect(() => {
    if (indexing && !loading) {
      const t = setTimeout(() => refresh().catch((e) => fail(e.message)), 1100);
      return () => clearTimeout(t);
    }
  }, [indexing, loading, c]);
  async function edit(action: string, id?: string) {
    if (action === "cancel") {
      await work(async () => {
        await api(base + "/cancel", "POST");
        setStopping(true);
        await refresh();
      });
      return;
    }
    if (action === "new" || action === "rename") {
      mode(action);
      dialog.current?.showModal();
      return;
    }
    if (
      action !== "index" &&
      !confirm(
        action === "delete"
          ? "Delete this collection, files, index and saved excerpts?"
          : "Remove this file and its saved excerpts?",
      )
    )
      return;
    await work(async () => {
      reset();
      if (action === "delete") {
        await api(base, "DELETE");
        await refresh();
        return;
      }
      if (action === "remove") await api(base + "/documents/" + id, "DELETE");
      if (action === "index" || (c?.documents.length || 0) > 1)
        await api(base + "/index", "POST");
      await refresh();
    });
  }
  async function upload(files: File[]) {
    if (!files.length) return;
    await work(async () => {
      reset();
      const errors: string[] = [];
      let added = 0;
      for (const f of files) {
        report("Uploading " + f.name);
        try {
          if (f.size > 12 * 1024 * 1024) throw Error("Over 12 MiB.");
          await api(base + "/documents", "POST", f);
          added++;
        } catch (e) {
          errors.push(f.name + " · " + (e as Error).message);
        }
      }
      if (added) await api(base + "/index", "POST");
      await refresh();
      fail(errors.join(" · "));
    });
  }
  async function inspect(h: Hit) {
    close();
    select(h);
    const n = serial.current;
    try {
      const ctx = await api<Context>(base + "/context", "POST", locator(h));
      if (n === serial.current) view(ctx);
    } catch (e) {
      if (n === serial.current) {
        close();
        fail((e as Error).message);
      }
    }
  }
  function save() {
    if (!hit) return;
    void work(async () => {
      if (mark) {
        await api(base + "/bookmarks/" + mark.id, "DELETE");
        check(chosen.filter((k) => k !== mark.id));
        if (saved) close();
      } else
        await api(base + "/bookmarks", "POST", {
          ...locator(hit),
          search: filters,
        });
      await refresh();
    });
  }
  const rows = saved ? c?.bookmarks : results?.results;
  return (
    <>
      <header>
        <div className="brand">
          <Aperture />
          ResearchLens <span>AI</span>
        </div>
        <div className="private">
          <ShieldCheck />
          Local workspace
        </div>
      </header>
      <div className="layout">
        <Library
          all={all}
          current={c}
          select={(id) =>
            work(async () => {
              reset();
              await refresh(id);
            })
          }
          busy={busy}
          progress={
            stopping && indexing ? "Stopping after the active step…" : progress
          }
          edit={edit}
          upload={upload}
        />
        <main>
          {unavailable > 0 && (
            <p role="alert">
              {unavailable} collection(s) could not be read. Originals are
              preserved. Check the storage folder or restore a backup.
            </p>
          )}
          <nav>
            <button
              disabled={loading}
              aria-pressed={!saved}
              onClick={() => {
                tab(false);
                close();
              }}
            >
              <Search />
              Search
            </button>
            <button
              disabled={loading || !c}
              aria-pressed={saved}
              onClick={() => {
                tab(true);
                close();
              }}
            >
              <Bookmark />
              Saved <span>{c?.bookmarks.length || 0}</span>
            </button>
          </nav>
          {error && (
            <div role="alert">
              {error}
              <button aria-label="Dismiss" onClick={() => fail("")}>
                <X />
              </button>
              {error.includes("offline") && (
                <button onClick={() => work(() => refresh())}>Reconnect</button>
              )}
            </div>
          )}
          {!c ? (
            <section className="welcome">
              <Layers />
              <h1>
                {loading
                  ? "Opening workspace…"
                  : "Create your first collection"}
              </h1>
              <p>
                Add PDF, DOCX or TXT files, wait for indexing, then search for
                passages and check each source before citing it.
              </p>
              <p>
                <small>
                  Files and saved searches stay on this computer, unencrypted.
                  Results can be related without answering your question.
                </small>
              </p>
              <button
                disabled={loading}
                className="primary"
                onClick={() => edit("new")}
              >
                <Plus />
                Create collection
              </button>
            </section>
          ) : (
            <>
              {!saved ? (
                <>
                  <h1>Search your sources</h1>
                  <form
                    key={c.id}
                    onSubmit={(e) => {
                      e.preventDefault();
                      const fd = new FormData(e.currentTarget);
                      const f = {
                        query: String(fd.get("q")).trim(),
                        source: String(fd.get("source")) || null,
                        kind: String(fd.get("kind")) || null,
                        page: Number(fd.get("page")) || null,
                        limit: Number(fd.get("limit")),
                      };
                      void work(async () => {
                        spin(true);
                        close();
                        show(null);
                        remember(f);
                        show(await api<Results>(base + "/search", "POST", f));
                      });
                    }}
                  >
                    <div className="bar">
                      <Search />
                      <input
                        name="q"
                        aria-label="Search query"
                        required
                        maxLength={500}
                        placeholder="Ask a question or enter keywords"
                        defaultValue={results ? filters?.query : ""}
                      />
                      <button
                        className="primary"
                        disabled={!ready || loading}
                        aria-label="Find passages"
                      >
                        <ArrowRight />
                      </button>
                    </div>
                    <div className="filters">
                      <select
                        name="source"
                        aria-label="Source"
                        defaultValue={results ? filters?.source || "" : ""}
                      >
                        <option value="">All sources</option>
                        {c.documents.map((d) => (
                          <option key={d.id}>{d.name}</option>
                        ))}
                      </select>
                      <select
                        name="kind"
                        aria-label="Type"
                        defaultValue={results ? filters?.kind || "" : ""}
                      >
                        <option value="">All types</option>
                        {["pdf", "docx", "txt"].map((k) => (
                          <option value={k} key={k}>
                            {k.toUpperCase()}
                          </option>
                        ))}
                      </select>
                      <input
                        type="number"
                        name="page"
                        aria-label="Page"
                        placeholder="Page"
                        min="1"
                        max="100"
                        defaultValue={results ? filters?.page || "" : ""}
                      />
                      <select
                        name="limit"
                        aria-label="Result limit"
                        defaultValue={results ? filters?.limit : 3}
                      >
                        {[3, 5, 10, 20].map((n) => (
                          <option key={n} value={n}>
                            Top {n}
                          </option>
                        ))}
                      </select>
                    </div>
                  </form>
                  <div className="notice">
                    <Info />
                    {results?.notice ||
                      "Ranked passages may be relevant without answering your question."}
                  </div>
                  {results && (
                    <div className="row">
                      <h2>{results.results.length} passages</h2>
                      {results.set_cosine !== null && (
                        <small>
                          Set cosine {results.set_cosine.toFixed(3)}
                        </small>
                      )}
                    </div>
                  )}
                  {!rows?.length && (
                    <div className="empty">
                      <Search />
                      <h3>
                        {searching
                          ? "Finding passages…"
                          : results
                            ? "No passages met these search settings"
                            : indexing
                              ? "Preparing your documents"
                              : ready
                                ? "Ready to explore"
                                : "Add documents to begin"}
                      </h3>
                      <p>
                        {results
                          ? "A missing result doesn’t rule out a fact. Try fewer keywords or clear a filter."
                          : ready
                            ? "Search across the indexed sources in this collection."
                            : "Use the sources panel to add and index your files."}
                      </p>
                    </div>
                  )}
                </>
              ) : (
                <>
                  <h1>Saved excerpts</h1>
                  <button
                    className="primary"
                    disabled={!chosen.length || busy}
                    onClick={() =>
                      work(async () =>
                        download(
                          await api(base + "/export", "POST", { ids: chosen }),
                        ),
                      )
                    }
                  >
                    <Download />
                    Export JSON ({chosen.length})
                  </button>
                  {!rows?.length && (
                    <p>
                      Save a passage from its source context to keep it here.
                    </p>
                  )}
                </>
              )}
              {rows?.map((h) => (
                <article
                  className={hit?.chunk_id === h.chunk_id ? "selected" : ""}
                  key={h.id || h.chunk_id}
                >
                  {saved && h.id && h.revision !== c.revision && (
                    <button
                      disabled={busy}
                      onClick={() =>
                        work(async () => {
                          await api(base + "/bookmarks/" + h.id, "DELETE");
                          check(chosen.filter((id) => id !== h.id));
                          await refresh();
                        })
                      }
                    >
                      Remove stale bookmark
                    </button>
                  )}
                  {saved && h.id && h.revision === c.revision && (
                    <label>
                      <input
                        type="checkbox"
                        checked={chosen.includes(h.id)}
                        onChange={(e) =>
                          check(
                            e.target.checked
                              ? [...chosen, h.id!]
                              : chosen.filter((v) => v !== h.id),
                          )
                        }
                      />{" "}
                      Include in export
                    </label>
                  )}
                  <button
                    className="card"
                    disabled={loading || h.revision !== c.revision}
                    onClick={() => inspect(h)}
                  >
                    <span className="row">
                      <strong>
                        {!saved && <b>{h.rank}</b>}
                        {h.filename}
                      </strong>
                      <small>
                        {h.page_kind === "physical" ? "PDF" : "Logical"} p.{" "}
                        {h.page}
                      </small>
                    </span>
                    <span className="quote">{h.passage}</span>
                    <span className="row">
                      <small>
                        BM25 {h.bm25.toFixed(2)} · Chars {h.start}–{h.end}
                      </small>
                      <em>
                        {h.revision !== c.revision
                          ? "Stale citation"
                          : "View context"}{" "}
                        <ArrowRight />
                      </em>
                    </span>
                  </button>
                </article>
              ))}
            </>
          )}
        </main>
        <Viewer
          key={hit?.chunk_id}
          hit={hit}
          context={context}
          close={close}
          base={base}
          saved={!!mark}
          save={save}
        />
      </div>
      <dialog ref={dialog} aria-label="Collection name">
        <form
          key={modal}
          onSubmit={(e) => {
            e.preventDefault();
            const name = new FormData(e.currentTarget).get("name");
            void work(async () => {
              const item = await api<Collection>(
                modal === "new" ? "" : base,
                modal === "new" ? "POST" : "PATCH",
                { name },
              );
              reset();
              await refresh(item.id);
            });
            dialog.current?.close();
          }}
        >
          <h2>{modal === "new" ? "New collection" : "Rename collection"}</h2>
          <input
            autoFocus
            name="name"
            aria-label="Name"
            required
            pattern=".*\S.*"
            maxLength={80}
            placeholder="Collection name"
            defaultValue={modal === "rename" ? c?.name : ""}
          />
          <div className="row">
            <button type="button" onClick={() => dialog.current?.close()}>
              Cancel
            </button>
            <button className="primary">
              {modal === "new" ? "Create" : "Rename"}
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
