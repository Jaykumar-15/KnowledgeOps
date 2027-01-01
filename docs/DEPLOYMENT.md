# Deployment Runbook

| | |
|---|---|
| **Status** | Draft v0.2 (M6, T-078; API host changed to Railway in T-081); first followed in T-079 |
| **Last updated** | 2027-01-01 |
| **Related docs** | [DEVELOPMENT.md](DEVELOPMENT.md) · [SECURITY.md](SECURITY.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [DECISIONS.md](DECISIONS.md) · [API_SPEC.md](API_SPEC.md) |

This document owns the **deployment procedures**: putting the assistant online,
updating it, rolling it back, rotating its key, and taking it down. Hosting choices
are in [D-051](DECISIONS.md#d-051-api-host-railway-free-uploaded-from-a-clean-folder)
(API) and [D-045](DECISIONS.md#d-045-hosting-koyeb-free-for-the-api-cloudflare-pages-for-the-frontend)
(frontend).

Facts about Railway were checked against its official pages on **2027-01-01**, and
about Cloudflare on **2026-12-04** (linked in each step). Free-tier offers change
often: re-check them before relying on them. Steps the docs don't confirm are marked
**(confirm in T-079)**.

---

## 1. Overview

```mermaid
flowchart LR
    Mac["Owner's Mac<br/>clean deploy folder"] -- "railway up" --> Railway["Railway Free<br/>builds the image, runs API + vector store"]
    GitHub["GitHub repo (main)"] -- "build on push" --> Pages["Cloudflare Pages<br/>static frontend + _headers"]
    Browser["Browser"] -- "HTTPS page" --> Pages
    Browser -- "HTTPS /api/chat (CORS)" --> Railway
    Railway -- "Gemini key (sealed variable)" --> Gemini["Gemini API (free tier)"]
```

- The **API** is uploaded from a clean folder on the owner's Mac, because the vector
  store must be included and can't come from git (RULES R4). Railway builds
  `backend/Dockerfile` and runs it. Never connect the GitHub repository to the
  Railway service: that build would have no vector store.
- The **frontend** is built by Cloudflare Pages from `main`. The API's address is
  built into the page and its Content-Security-Policy
  ([D-048](DECISIONS.md#d-048-security-headers-generated-from-the-api-address)), so
  the API must exist **before** the frontend is built.
- The API accepts requests only from the frontend's address (`CORS_ALLOWED_ORIGINS`),
  so the frontend's address must be set on the API **after** the frontend exists.

### 1.1 Settings

Placeholders used below: `<tag>` is the short commit hash
(`git rev-parse --short HEAD`); `<project-id>` is the Railway project's ID (in its
settings); `<api-host>` and `<pages-host>` are the addresses Railway and Cloudflare
give you.

**Railway (API) service variables.** Every other setting keeps its default from
[`.env.example`](../.env.example).

| Variable | Value | Why |
|---|---|---|
| `GEMINI_API_KEY` | The production key, then **sealed** ([sealed variables](https://docs.railway.com/variables)) | [SECURITY §1](SECURITY.md#1-handling-the-gemini-api-key) |
| `RAG_MIN_RELEVANCE` | `0.65` | Required; the server won't start without it ([D-025](DECISIONS.md#d-025-relevance-threshold-065)) |
| `CORS_ALLOWED_ORIGINS` | `https://<pages-host>` (no path, no `/` at the end) | Only the frontend may call the API |
| `RAILWAY_DOCKERFILE_PATH` | `backend/Dockerfile` | The Dockerfile isn't at the top of the folder ([Dockerfiles](https://docs.railway.com/builds/dockerfiles)) |

- `PORT` is not set by hand: Railway provides it
  ([health checks](https://docs.railway.com/deployments/healthchecks)).
- Leave `TRUSTED_PROXY_HOPS` at `0`. Railway documents `X-Real-IP` for the client's
  address ([specs](https://docs.railway.com/networking/public-networking/specs-and-limits)) but not how
  it fills `X-Forwarded-For`, which the API reads. Until T-079 measures it, visitors
  may be counted together; the shared limit has the same 9 a minute, so nothing is
  less protected ([API_SPEC §5](API_SPEC.md#5-rate-limiting)).

**Cloudflare Pages (frontend) build settings.**

| Setting | Value |
|---|---|
| Production branch | `main` |
| Root directory | `frontend` |
| Build command | `npm run build` |
| Build output directory | `dist` |
| Variable `VITE_API_BASE_URL` | `https://<api-host>` (public: it is built into the page) |
| Variable `NODE_VERSION` | `24` (the version CI and development use; Cloudflare's v3 build image defaults to 22) |
| Preview branches | **None** (preview builds would be public copies the API's CORS rejects) |

## 2. Owner-Only Steps

Only the owner does these; AI assistants never see tokens or the Gemini key
(RULES R1, R2). Add no paid plan, card, or billing on any service
([RULES R12](RULES.md#1-non-negotiable-rules)).

| # | Step | Notes |
|---|---|---|
| O1 | Create a **Railway** account with GitHub | ✅ 2027-01-01: Full Trial, no card asked. A Limited Trial would restrict outbound network access ([Free plan](https://docs.railway.com/pricing/free-plan)). |
| O2 | Create a **Cloudflare** account | Pages Free: 500 builds a month, one at a time ([limits](https://developers.cloudflare.com/pages/platform/limits/)). |
| O3 | Create a **new production Gemini key** in Google AI Studio | Separate from the development key ([SECURITY §1](SECURITY.md#1-handling-the-gemini-api-key)); same free-tier project rules. |
| O4 | Install the Railway CLI and sign in: `brew install railway`, then `railway login` | [CLI](https://docs.railway.com/cli). |
| O5 | Enter the Gemini key in Railway (§3.3) and seal it | Typed into Railway's form only, never into a chat, file, command, or commit. |
| O6 | Switch from the Trial to the **Free** plan when the trial ends | See §4.3. |

The Koyeb plan's GitHub tokens and the `knowledgeops-api` package are no longer
needed (D-051): revoke the tokens, and delete the package once the site works.

## 3. First Deployment

### 3.1 Before you start

1. `main` is up to date, the working tree is clean, and CI passed.
2. The vector store is ingested and current
   ([DEVELOPMENT §6](DEVELOPMENT.md#6-ingestion-planned-available-from-m1)).
3. The API server isn't running locally, so the store isn't in use while it is copied.

### 3.2 Prepare the deploy folder

From the repo root:

```bash
TAG=$(git rev-parse --short HEAD)
DEPLOY=~/knowledgeops-deploys/$TAG
mkdir -p ~/knowledgeops-deploys
mkdir "$DEPLOY"                # fails if this tag exists: use a suffix, e.g. $TAG-r2
git archive HEAD .dockerignore backend/Dockerfile backend/app \
  backend/pyproject.toml backend/uv.lock backend/.python-version | tar -x -C "$DEPLOY"
cp -R chroma_db "$DEPLOY"/
find "$DEPLOY" -name '.env*'   # must print nothing
```

- **Never run `railway up` in the repository itself.** It skips git-ignored files, so
  the vector store would be missing, and its `--no-gitignore` option would also
  upload `.env` ([railway up](https://docs.railway.com/cli/up)). `git archive` copies committed files
  only, so `.env` can't get in.
- Optional check: build and run the image locally from this folder
  ([DEVELOPMENT §3.1](DEVELOPMENT.md#31-api-container-image-t-076)).
- **Keep the last two working folders:** they are what rollback uses (§5). They hold
  the vector store, so keep them out of git and shared places.

### 3.3 Create the Railway service

1. In the Railway dashboard, create an **empty project**, then an **empty service**
   named `api`. Don't connect a repository.
2. **Variables:** add the four in §1.1. For now set `CORS_ALLOWED_ORIGINS` to
   `http://localhost:5173` (a valid placeholder); it is changed in §3.5. Seal
   `GEMINI_API_KEY` from its ⋮ menu; a sealed value can't be shown again.
3. **Settings:** health check type HTTP, path `/api/health`
   ([health checks](https://docs.railway.com/deployments/healthchecks)). Turn on **Serverless**
   ([cost control](https://docs.railway.com/pricing/cost-control)), so the trial sleeps like the Free
   plan and spends less of its credit.
4. **Upload and deploy** from the deploy folder:
   ```bash
   cd "$DEPLOY" && railway up --project <project-id> --environment production --service api
   ```
5. **Settings → Networking → Generate Domain**
   ([domains](https://docs.railway.com/networking/domains/working-with-domains)). Note the address
   (`<api-host>`, ending in `.up.railway.app`) and check that
   `curl https://<api-host>/api/health` returns `{"status":"ok"}`.

If it doesn't start, read the deployment's logs: a bad setting or a store that
doesn't match the settings stops the server with one line naming the setting, never
its value ([DEVELOPMENT §3](DEVELOPMENT.md#3-backend)).

### 3.4 Create the Cloudflare Pages project

Cloudflare now suggests Workers for new sites; this project stays on Pages
([D-048](DECISIONS.md#d-048-security-headers-generated-from-the-api-address)).

1. *Workers & Pages → Create application → Pages → Import an existing Git
   repository* → GitHub → this repository
   ([Git integration](https://developers.cloudflare.com/pages/get-started/git-integration/)).
   The project name becomes the address `<project>.pages.dev`; choose it carefully.
2. Enter the build settings from §1.1, including both variables, then *Save and
   Deploy* ([build configuration](https://developers.cloudflare.com/pages/configuration/build-configuration/),
   [build image](https://developers.cloudflare.com/pages/configuration/build-image/)).
   The build stops if `VITE_API_BASE_URL` isn't `https`.
3. *Settings → Builds → Branch control:* set preview branches to **None**
   ([branch build controls](https://developers.cloudflare.com/pages/configuration/branch-build-controls/)).
   Pull requests from this repository may still get preview URLs; they can't call
   the API because of CORS **(confirm in T-079)**.
4. Note the address (`<pages-host>`).

### 3.5 Connect the two

1. In Railway, set `CORS_ALLOWED_ORIGINS=https://<pages-host>` and deploy the change.
2. Open `https://<pages-host>` and ask one README demonstration question.
3. Run the checks in §8. The full smoke test, wake-up timing, and security review
   are T-079.

## 4. Updating

### 4.1 After a code change or re-ingestion (API)

1. Merge to `main`, then re-ingest if the sources changed.
2. Prepare a new deploy folder (§3.2). After a re-ingestion without a code change,
   the tag already exists: use a suffix such as `<tag>-r2`.
3. Run `railway up` from the new folder (§3.3, step 4).
4. Run §8.

### 4.2 Frontend

Merging to `main` builds and deploys the frontend automatically. If the API's
address changes, update `VITE_API_BASE_URL` in Pages and retry the latest
deployment: the variable is read only at build time.

### 4.3 When the trial ends

The trial ends after 30 days (about **2027-01-31**) or when its $5 is spent, and the
service **stops**. Choose the **Free** plan on Railway's
[Plans page](https://railway.com/workspace/plans), then redeploy (§3.3, step 4) and
run §8 ([Free plan](https://docs.railway.com/pricing/free-plan)). Don't choose Hobby: it needs a card.

On the Free plan the service gets 0.5 GB of memory, up to 1 vCPU, and $5 of usage a
month. It sleeps after 5–10 minutes without traffic, and stops until the next month
if the $5 runs out (nothing is charged). At the measured 137 MiB, memory would cost
about $1.40 even if it never slept.

## 5. Rolling Back

- **API:** run `railway up` from the previous working deploy folder (§3.3, step 4).
  Railway's own **Rollback** button also restores an earlier deployment, but the Free
  plan keeps removed images for only 24 hours
  ([deployment actions](https://docs.railway.com/deployments/deployment-actions),
  [image retention](https://docs.railway.com/pricing/plans)).
- **Frontend:** *Pages project → Deployments →* (⋯) *→ Rollback to this deployment*
  on the last good production deployment
  ([rollbacks](https://developers.cloudflare.com/pages/configuration/rollbacks/)).
  Preview deployments can't be rollback targets.
- After a rollback, run §8 and record what happened in [MEMORY.md](MEMORY.md).

## 6. Rotating the Gemini Key

Do this on a schedule, when someone who saw the key leaves, or at once if it leaked
(then follow [SECURITY §2](SECURITY.md#2-if-the-api-key-leaks) as well).

1. Create a new key in Google AI Studio (O3).
2. In Railway, edit the sealed `GEMINI_API_KEY` variable from its ⋮ menu and deploy
   the change.
3. Ask one question on the live site to check the new key works.
4. Revoke the old key in Google AI Studio.
5. Record the date in [MEMORY.md](MEMORY.md), never the key.

## 7. Taking the Site Down

- **Quickly (reversible):** remove the active deployment in Railway (⋮ → *Remove*,
  [deployment actions](https://docs.railway.com/deployments/deployment-actions)). The page still loads but
  every question gets an error message. Bring it back with `railway up` (§3.3, step 4).
- **Fully:**
  1. Delete the Railway project, which holds the service and its variables.
  2. Delete the Pages project: *Settings → General → Delete project*
     ([Git integration](https://developers.cloudflare.com/pages/get-started/git-integration/)).
     Cloudflare's docs show no way to pause a Pages site.
  3. Revoke the production Gemini key.
  4. Record it in [MEMORY.md](MEMORY.md).

If personal data or unapproved content was ingested, take the API down first, then
follow [SECURITY §3](SECURITY.md#3-if-personal-data-or-unapproved-content-is-ingested),
and delete the deploy folders that contain it.

## 8. Checks After Each Deployment

No Gemini call except step 4, which asks one question (owner's approval, within the
D-029 budget).

1. `curl https://<api-host>/api/health` returns `{"status":"ok"}`. The first request
   after a sleep may return `502` ([Serverless](https://docs.railway.com/deployments/serverless)): try again.
2. `curl -sI https://<pages-host>` shows `content-security-policy` with
   `connect-src https://<api-host>`, and `strict-transport-security`.
3. The page loads with no errors in the browser console (a CSP error means a
   wrong `VITE_API_BASE_URL`).
4. One question gets an answer with sources.
5. The Railway logs show one metadata line per request and no question text
   ([RULES R5](RULES.md#1-non-negotiable-rules)).
