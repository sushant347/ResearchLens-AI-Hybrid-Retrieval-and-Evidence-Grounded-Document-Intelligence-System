import {
  Plus,
  Trash2,
  FileText,
  UploadCloud,
  RefreshCw,
  PencilLine,
  FolderOpen,
} from "lucide-react";
import { useRef } from "react";
import type { Collection } from "./api";
type Props = {
  all: Collection[];
  current: Collection | null;
  select: (id: string) => void;
  edit: (mode: string, id?: string) => void;
  upload: (files: File[]) => void;
  busy: boolean;
  progress: string;
};
export function Library({
  all,
  current: c,
  select,
  edit,
  upload,
  busy,
  progress,
}: Props) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <aside className="library">
      <div className="row">
        <h2>
          <FolderOpen /> Collections
        </h2>
        <button
          disabled={busy}
          aria-label="Create collection"
          title="Create collection"
          onClick={() => edit("new")}
        >
          <Plus />
        </button>
      </div>
      {c ? (
        <>
          <select
            aria-label="Active collection"
            disabled={busy}
            value={c.id}
            onChange={(e) => select(e.target.value)}
          >
            {all.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
          <div className="row minor">
            <button disabled={busy} onClick={() => edit("rename")}>
              <PencilLine /> Rename
            </button>
            <button disabled={busy} onClick={() => edit("delete")}>
              <Trash2 /> Delete
            </button>
          </div>
          <hr />
          <div className="row">
            <h2>
              Sources <span>{c.documents.length}</span>
            </h2>
            {!!c.documents.length && (
              <button
                disabled={busy}
                onClick={() => edit("index")}
                title="Reindex sources"
                aria-label="Reindex sources"
              >
                <RefreshCw />
              </button>
            )}
          </div>
          <input
            hidden
            ref={input}
            aria-label="Upload documents"
            type="file"
            multiple
            accept=".txt,.pdf,.docx"
            onChange={(e) => {
              upload(Array.from(e.target.files || []));
              e.target.value = "";
            }}
          />
          <button
            disabled={busy}
            className="drop"
            onClick={() => input.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (!busy) upload(Array.from(e.dataTransfer.files));
            }}
          >
            <UploadCloud />
            Add documents<small>PDF, DOCX, TXT · 12 MiB each</small>
          </button>
          <p className="state" role="status">
            {progress ||
              (c.status === "indexing"
                ? "Indexing " + c.done + " / " + c.documents.length
                : c.status === "ready"
                  ? "Ready to search"
                  : c.status === "empty"
                    ? "No documents yet"
                    : c.status === "partial"
                      ? "Partial index · check warnings"
                      : c.status)}
          </p>
          {["queued", "indexing"].includes(c.status) && (
            <>
              <progress
                aria-label="Sources processed"
                value={c.done || 0}
                max={c.documents.length || 1}
              />
              <button
                className="outline"
                disabled={!!progress}
                onClick={() => edit("cancel")}
              >
                Stop indexing
              </button>
            </>
          )}
          {c.status === "partial" && (
            <p>
              Only readable pages are searchable. Check the warnings below, then
              retry indexing.
            </p>
          )}
          {c.error && <p className="error">{c.error}</p>}
          {["pending", "failed"].includes(c.status) && (
            <button
              className="primary"
              disabled={busy}
              onClick={() => edit("index")}
            >
              Index sources
            </button>
          )}
          {c.documents.map((d) => (
            <div className="source" key={d.id}>
              <FileText />
              <div>
                {d.name}
                <small>
                  {d.status} ·{" "}
                  {d.pages
                    ? d.pages + " pg"
                    : Math.ceil(d.size / 1024) + " KiB"}
                </small>
                {d.warnings.map((w, i) => (
                  <small className="error" key={i}>
                    {w}
                  </small>
                ))}
              </div>
              <button
                disabled={busy}
                aria-label={"Remove " + d.name}
                onClick={() => edit("remove", d.id)}
              >
                <Trash2 />
              </button>
            </div>
          ))}
        </>
      ) : (
        <button className="outline" onClick={() => edit("new")}>
          <Plus />
          New collection
        </button>
      )}
    </aside>
  );
}
