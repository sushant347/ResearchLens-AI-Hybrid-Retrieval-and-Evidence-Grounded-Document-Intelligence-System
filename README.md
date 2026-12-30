# ResearchLens AI

Search local PDFs, DOCX files and text documents. Inspect each matching passage in context, check the original page and export saved citations as JSON.

[Windows setup](docs/WEEK09_PRODUCT_GUIDE.md#first-launch-on-windows) · [Watch the walkthrough](docs/week09/walkthrough.webm) · [Backup and restore](docs/LOCAL_BETA_GUIDE.md) · [Privacy](docs/LOCAL_PRIVACY_BOUNDARIES.md)

![ResearchLens showing a highlighted passage and the surrounding source text](docs/week11/context.png)

## Run the local workspace

Follow the [first launch guide](docs/WEEK09_PRODUCT_GUIDE.md) to prepare Python 3.12, Node 24, the locked dependencies and the pinned MiniLM model. After setup, run this command in PowerShell 7 from the repository root.

```powershell
./scripts/start_product.ps1
```

Open [the local workspace](http://127.0.0.1:8765), create a collection and add documents you are authorized to use. Wait for indexing to finish. If a collection is partial, review the page warnings before interpreting an empty search result.

**Local engineering beta.** The app runs on one trusted computer. Documents, indexes and backups are unencrypted. Second-machine testing and participant sessions remain pending. See the [validation report](docs/WEEK11_COMPLETION.md).

## How to interpret results

BM25 ranks the passages. A cosine threshold of 0.375 filters the result set. In the [published comparison](docs/WEEK08_RESULTS.md), the top three passages contained all labelled evidence for 184 of 190 supported requests. After filtering, 166 retained complete evidence. Related passages also appeared for 138 of 163 unsupported requests. Read the source before drawing a conclusion.

## Explore the project

| Goal | Where to start |
|---|---|
| Understand the experiments | [Research summary](docs/RESEARCHLENS_RESEARCH_SUMMARY.md) · [Weeks 1–11](ResearchLens_AI_Progress.md) |
| Browse an earlier version | [Milestone snapshots and reports](docs/MILESTONES.md) |
| Check the measurements | [Offline audit](docs/CROSS_WEEK_CHECKS.md) · [Long-document benchmark](docs/WEEK11_CORPUS_BENCHMARK.md) |
| Review recent fixes | [Reliability review](docs/DECEMBER_RELIABILITY.md) · [Citation regression](docs/WEEK11_ISSUES_AND_FIXES.md) |
| Use the command line | [Stable search demo](docs/STABLE_DEMO_GUIDE.md) · [Early CLI experiments](docs/RESEARCH_CLI.md) |
