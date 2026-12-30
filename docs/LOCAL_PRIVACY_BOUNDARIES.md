# Local data and privacy

ResearchLens is for one trusted user on one machine. The app binds to 127.0.0.1. The server checks Host and browser origin and requires a custom header on changes. These checks cannot authenticate other programs on the same computer. Keep the port private. Use one process per storage directory.

The default .researchlens directory contains unencrypted originals under generated IDs, cleaned page text, collection metadata, saved queries, excerpts and vector indexes. Backups contain originals and saved searches, also unencrypted. Protect both with your operating system account and disk controls. Avoid sensitive material if that protection is insufficient. Exported files, clipboard history and separate backups persist after deletion. The app does not guarantee secure erasure.

The first installation contacts package registries and the public model host. In normal operation the server uses a local embedding model in offline mode, serves bundled assets and suppresses request logs. The automated Chrome journey monitored HTTP and HTTPS requests made by the page and observed only its loopback origin. This check did not capture system traffic or independently audit local processes.

Upload checks limit extensions, sizes, archive expansion and page counts. Extraction and PDF rasterization run with time bounds. They share the user's privileges and have no hard memory quota or OS sandbox. Use trusted documents and backups. The UI displays excerpts as text and original files as downloads. Verify an original before opening it in another application.

The restore utility accepts version 1 stored ZIP entries only. It checks the exact member list, file types, counts, hashes, generated identifiers and citations. Source hashes detect changes relative to the supplied manifest. They cannot authenticate a backup's author. Indexes are rebuilt locally. A damaged collection is isolated on startup. Stop the app and keep a copy of the original directory before recovery. No independent security audit has been conducted.
