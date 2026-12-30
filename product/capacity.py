"""Measure public project fixtures only, using a dedicated new local data root."""

import ctypes
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Thread

import httpx
import numpy as np

from .server import LocalServer, Workspace


def memory():
    if os.name != "nt":
        return None
    counters = (ctypes.c_size_t * 9)()
    counters[0] = ctypes.sizeof(counters)
    if ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(-1),
        ctypes.byref(counters),
        ctypes.sizeof(counters),
    ):
        return round(counters[2] / 1048576, 1)
    return None


def fixtures():
    base = Path("data/week08_dev")
    small = [base / n for n in ["lumen.txt", "northwind.docx", "echo.pdf"]]
    medium = sorted(base.glob("*.*"))
    large = (
        medium
        + sorted(Path("data/week06_dev").glob("*.*"))
        + sorted(Path("data/week05_confirmatory").glob("*.*"))
    )
    return {
        "small": small,
        "medium": medium,
        "large": large,
        "mixed": [*small, Path("data/week02/intake-scan.pdf")],
    }


def run(root, restart):
    target = root / ("restart.json" if restart else "initial.json")
    if target.exists():
        raise FileExistsError(target)
    if not restart:
        root.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    w = Workspace(root / "library")
    if restart:
        w.worker.submit(lambda: None).result()
    result = {"startup_seconds": time.perf_counter() - start}
    with LocalServer(w, 0) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.server_port}"
        with httpx.Client(
            base_url=origin,
            headers={"Origin": origin, "X-ResearchLens": "local"},
            trust_env=False,
            timeout=120,
        ) as client:
            small_path = None
            for name, files in fixtures().items():
                if restart:
                    c = next(x for x in w.collections.values() if x["name"] == name)
                else:
                    c = w.create(name)
                    for p in files:
                        w.upload(c, p.name, p.read_bytes())
                path = "/api/collections/" + c["id"]
                query = [
                    "Who owns the Lumen relay?",
                    "Who owns the Echo pump?",
                    "Who installed the Northwind relay?",
                ]

                def search(i, path=path, query=query):
                    t = time.perf_counter()
                    response = client.post(
                        path + "/search", json={"query": query[i % 3]}
                    )
                    if response.status_code == 409:
                        return response.json()["status"]
                    assert response.raise_for_status().json()["results"]
                    return (time.perf_counter() - t) * 1000

                if not restart:
                    future = w.queue(c)
                    assert search(0) == "index_not_ready"
                    if name == "large":
                        result["other_collection_ms"] = search(0, small_path)
                    future.result()
                if name == "small":
                    small_path = path
                if c["status"] not in ("ready", "partial"):
                    raise RuntimeError(c.get("error"))
                search(0)
                samples = [search(i) for i in range(30)]
                with ThreadPoolExecutor(max_workers=3) as executor:
                    burst = list(executor.map(search, range(6)))
                hit = client.post(
                    path + "/search",
                    json={"query": query[1], "kind": "pdf", "source": "echo.pdf"},
                ).json()["results"][0]
                t = time.perf_counter()
                png = client.get(
                    path
                    + "/preview/"
                    + "/".join(hit[k] for k in ("document_id", "revision", "chunk_id"))
                ).raise_for_status()
                assert png.content.startswith(b"\x89PNG")
                preview = (time.perf_counter() - t) * 1000
                result[name] = {
                    "files": [
                        {
                            k: d[k]
                            for k in (
                                "name",
                                "sha256",
                                "size",
                                "pages",
                                "kind",
                                "status",
                            )
                        }
                        for d in c["documents"]
                    ],
                    "cached": c["cached"],
                    "status": c["status"],
                    "index_seconds": c["seconds"],
                    "chunks": len(w.active(c)[0].index.chunks),
                    "ocr_pages": sum(
                        p[2] == "ocr"
                        for d in c["documents"]
                        if d["status"] == "ready"
                        for p in w.pages(c, d, False)["pages"]
                    ),
                    "disk_bytes": sum(
                        f.stat().st_size for f in w.folder(c).rglob("*") if f.is_file()
                    ),
                    "query_lengths": list(map(len, query)),
                    "samples_ms": samples,
                    "percentiles_ms": np.percentile(samples, [50, 95, 100]).tolist(),
                    "burst_ms": burst,
                    "preview_ms": preview,
                    "process_mib": memory(),
                }
                print(
                    name,
                    c["status"],
                    c["cached"],
                    result[name]["percentiles_ms"],
                    flush=True,
                )
                target.write_text(json.dumps(result, indent=2), encoding="utf8")
        server.shutdown()
    w.worker.shutdown()


if __name__ == "__main__":
    run(Path(sys.argv[1]), "--restart" in sys.argv)
