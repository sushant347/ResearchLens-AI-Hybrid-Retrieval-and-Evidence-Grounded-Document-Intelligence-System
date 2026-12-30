export type Source = {
  id: string;
  name: string;
  kind: string;
  status: string;
  warnings: string[];
  pages: number | null;
  size: number;
};
export type Filters = {
  query: string;
  source: string | null;
  kind: string | null;
  page: number | null;
  limit: number;
};
export type Hit = {
  id?: string;
  chunk_id: string;
  document_id: string;
  filename: string;
  source_hash: string;
  page: number;
  page_kind: string;
  start: number;
  end: number;
  revision: string;
  query: string;
  passage: string;
  bm25: number;
  rank: number;
  filters?: Filters;
};
export type Collection = {
  name: string;
  id: string;
  status: string;
  documents: Source[];
  bookmarks: Hit[];
  done: number;
  revision: string | null;
  error: string | null;
};
export type Context = { before: string; quote: string; after: string };
export type Results = {
  status: string;
  results: Hit[];
  notice: string;
  set_cosine: number | null;
};
export function locator(h: Hit) {
  return {
    document_id: h.document_id,
    chunk_id: h.chunk_id,
    revision: h.revision,
  };
}
export function citation(h: Hit) {
  return (
    h.filename +
    " · " +
    h.page_kind +
    " page " +
    h.page +
    " · cleaned characters " +
    h.start +
    "–" +
    h.end +
    " · " +
    h.document_id
  );
}
export async function api<T>(
  path = "",
  method = "GET",
  value?: unknown,
): Promise<T> {
  const file = value instanceof File ? value : null;
  let response: Response;
  try {
    response = await fetch("/api/collections" + path, {
      method,
      headers: {
        "X-ResearchLens": "local",
        ...(file
          ? { "X-Filename": encodeURIComponent(file.name) }
          : { "Content-Type": "application/json" }),
      },
      body: file ?? JSON.stringify(value),
    });
  } catch {
    throw Error("Local service offline. Start ResearchLens and try again.");
  }
  const body = await response.json();
  if (!response.ok) throw Error(body.message || "Operation failed.");
  return body;
}
export function download(data: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "researchlens-citations.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
