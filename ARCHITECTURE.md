# CertPrepper architecture

The short version. The full description of every part, with diagrams, is [`docs/technical-management.md`](docs/technical-management.md); the rules for working on the code and the file-by-file map are in `CLAUDE.md`; how to run it is in `README.md`.

## Overview

```mermaid
flowchart TB
    B["browser (React)"] --> SWA["Static Web App<br/>sign-in, serves the app, proxies /api"]
    SWA -->|"identity header"| FN["Function: Django + DRF (API only)"]
    FN --> ST[("Storage: tables, blobs, queues")]
    FN --> AI["AI Foundry: embeddings, chat model"]
    JOBS["Container Apps jobs<br/>PDF worker, weekly rebuild, import worker"] --> ST
    JOBS --> AI
```

Locally Docker Compose runs the same code with Azurite instead of Azure Storage and a password login.

## Where to read next

| Question | Chapter of the technical management document |
|---|---|
| What runs where in Azure, who may touch what | 2 Where it runs: Azure |
| How sign-in and roles work | 4 A request and who is asking, 5 Roles and permissions |
| How data is stored | 6 Data and storage |
| Question formats and life cycle | 7 Questions |
| Banks and data files | 8 Getting content in |
| Uploading files and PDF dumps, review, commit | 9 Bulk import |
| PDFs, exam mode, flags, administration | 11, 12, 13 |
| Limits, thresholds, prompts | 15 Configuration (`backend/config/system.toml`) |
| Deploying and fixing things | 18 Operating it |
