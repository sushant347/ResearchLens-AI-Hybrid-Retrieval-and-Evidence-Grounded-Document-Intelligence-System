import {
  Bookmark,
  BookmarkCheck,
  Copy,
  Download,
  FileText,
  X,
} from "lucide-react";
import { useState } from "react";
import { citation, type Context, type Hit } from "./api";
export function Viewer({
  hit,
  context,
  close,
  save,
  saved,
  base,
}: {
  hit: Hit | null;
  context: Context | null;
  close: () => void;
  save: () => void;
  saved: boolean;
  base: string;
}) {
  const [feedback, set] = useState("");
  async function copy(h: Hit) {
    try {
      await navigator.clipboard.writeText(h.passage + "\n\n" + citation(h));
      set("Copied");
    } catch {
      set("Copy unavailable");
    }
    setTimeout(() => set(""), 2200);
  }
  return (
    <aside
      className={"viewer " + (hit ? "open" : "")}
      aria-label="Evidence viewer"
    >
      <div className="row">
        <h2>Source context</h2>
        {hit && (
          <button aria-label="Close context" onClick={close}>
            <X />
          </button>
        )}
      </div>
      {!hit ? (
        <div className="hint">
          <FileText />
          <h3>Inspect a passage</h3>
          <p>
            Select a search result to see its surrounding text and citation.
          </p>
        </div>
      ) : (
        <>
          <h3>{hit.filename}</h3>
          <small>
            {hit.page_kind === "physical" ? "PDF page" : "Logical page"}{" "}
            {hit.page} · Characters {hit.start}–{hit.end}
          </small>
          {!context ? (
            <p>Context unavailable or loading…</p>
          ) : (
            <>
              <div className="excerpt">
                {context.before}
                <mark>{context.quote}</mark>
                {context.after}
              </div>
              <div className="tools">
                <button className="primary" onClick={save}>
                  {saved ? <BookmarkCheck /> : <Bookmark />}
                  {saved ? "Unsave" : "Save excerpt"}
                </button>
                <button className="outline" onClick={() => copy(hit)}>
                  <Copy />
                  {feedback || "Copy"}
                </button>
              </div>
              <details>
                <summary>Citation details</summary>
                <p>{citation(hit)}</p>
                <small>Offsets refer to cleaned page text. End excluded.</small>
                <p>SHA-256 · {hit.source_hash}</p>
              </details>
              <a
                href={
                  "/api/collections" +
                  base +
                  "/documents/" +
                  hit.document_id +
                  "/file"
                }
                download={hit.filename}
              >
                <Download /> Download original
              </a>
            </>
          )}
        </>
      )}
    </aside>
  );
}
