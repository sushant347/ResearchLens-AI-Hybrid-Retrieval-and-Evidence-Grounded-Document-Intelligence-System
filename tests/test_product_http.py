from threading import Thread

import httpx

from product.evidence import Workspace
from product.server import LocalServer


def test_local_contract(tmp_path):
    w = Workspace(tmp_path)
    with LocalServer(w, 0) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        try:
            with httpx.Client(base_url=url, trust_env=False) as client:
                assert client.get("/api/health").json()["status"] == "online"
                assert (
                    client.get(
                        "/api/health", headers={"Host": "other.example"}
                    ).status_code
                    == 403
                )
                path = "/api/collections"
                assert client.post(path, json={"name": "bad"}).status_code == 403
                client.headers.update({"Origin": url, "X-ResearchLens": "local"})
                assert (
                    client.post(
                        path, headers={"Origin": "https://other.example"}, json={}
                    ).status_code
                    == 403
                )
                assert client.post(path, content=b"{").status_code == 400
                c = client.post(path, json={"name": "New"}).json()
                path += "/" + c["id"]
                assert (
                    client.patch(path, json={"name": "Renamed"}).json()["name"]
                    == "Renamed"
                )
                for bad in [
                    {"query": ""},
                    {"query": "x" * 501},
                    {"query": "x", "limit": 21},
                    {"query": "x", "page": 0},
                    {"query": "x", "mode": "answer"},
                ]:
                    assert (
                        client.post(path + "/search", json=bad).json()["status"]
                        == "invalid_query"
                    )
                assert (
                    client.post(path + "/search", json={"query": "term"}).json()[
                        "status"
                    ]
                    == "index_not_ready"
                )
                assert (
                    client.post(
                        path + "/documents",
                        headers={"X-Filename": "..%2Fsecret.txt"},
                        content=b"text",
                    ).status_code
                    == 400
                )
                doc = client.post(
                    path + "/documents",
                    headers={"X-Filename": "note.txt"},
                    content=b"<script>plain text</script>",
                ).json()
                uri = path + "/documents/" + doc["id"] + "/file"
                assert client.get(uri).headers["content-disposition"] == "attachment"
                assert client.delete(path).status_code == 200
                assert client.get(uri).status_code == 404
        finally:
            server.shutdown()
            w.worker.shutdown()
