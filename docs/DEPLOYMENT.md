# Deployment Runbook

| | |
|---|---|
| **Status** | Draft v0.1 (M6, T-078); first followed in T-079 |
| **Last updated** | 2026-12-04 |
| **Related docs** | [DEVELOPMENT.md](DEVELOPMENT.md) · [SECURITY.md](SECURITY.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [DECISIONS.md](DECISIONS.md) · [API_SPEC.md](API_SPEC.md) |

This document owns the **deployment procedures**: putting the assistant online,
updating it, rolling it back, rotating its key, and taking it down. Hosting choices
are in [D-045](DECISIONS.md#d-045-hosting-koyeb-free-for-the-api-cloudflare-pages-for-the-frontend),
[D-047](DECISIONS.md#d-047-api-container-image-built-locally), and
[D-049](DECISIONS.md#d-049-api-image-registry-github-container-registry-private);
building the image is in [DEVELOPMENT §3.1](DEVELOPMENT.md#31-api-container-image-t-076).

Facts about Koyeb, Cloudflare, and GitHub were checked against their official pages
on **2026-12-04** (linked in each step). Free-tier offers change often: re-check
them before relying on them. Steps the docs don't confirm are marked
**(confirm in T-079)**.

---

## 1. Overview

```mermaid
flowchart LR
    Mac["Owner's Mac<br/>build image (Colima)"] -- "docker push" --> GHCR["GitHub Container Registry<br/>ghcr.io (private image)"]
    GHCR -- "pull (read-only token)" --> Koyeb["Koyeb Free<br/>API + vector store"]
    GitHub["GitHub repo (main)"] -- "build on push" --> Pages["Cloudflare Pages<br/>static frontend + _headers"]
    Browser["Browser"] -- "HTTPS page" --> Pages
    Browser -- "HTTPS /api/chat (CORS)" --> Koyeb
    Koyeb -- "Gemini key (Koyeb secret)" --> Gemini["Gemini API (free tier)"]
```

- The **API** runs from a container image built locally, because the vector store
  is inside it and can't come from git (RULES R4). The image is pushed to a
  **private** package on GitHub Container Registry and Koyeb pulls it.
- The **frontend** is built by Cloudflare Pages from `main`. The API's address is
  built into the page and its Content-Security-Policy
  ([D-048](DECISIONS.md#d-048-security-headers-generated-from-the-api-address)), so
  the API must exist **before** the frontend is built.
- The API accepts requests only from the frontend's address (`CORS_ALLOWED_ORIGINS`),
  so the frontend's address must be set on the API **after** the frontend exists.

### 1.1 Settings

Placeholders used below: `<gh-user>` is the GitHub account name in **lower case**
(registry names must be lower case); `<tag>` is the short commit hash
(`git rev-parse --short HEAD`); `<api-host>` and `<pages-host>` are the addresses
Koyeb and Cloudflare give you.

**Koyeb (API) environment variables.** Every other setting keeps its default
from [`.env.example`](../.env.example).

| Variable | Value | Why |
|---|---|---|
| `GEMINI_API_KEY` | `{{ secret.GEMINI_API_KEY }}` (a Koyeb secret, never a plain value) | [SECURITY §1](SECURITY.md#1-handling-the-gemini-api-key) |
| `RAG_MIN_RELEVANCE` | `0.65` | Required; the server won't start without it ([D-025](DECISIONS.md#d-025-relevance-threshold-065)) |
| `TRUSTED_PROXY_HOPS` | `1` | Koyeb's edge adds one `X-Forwarded-For` entry ([API_SPEC §5](API_SPEC.md#5-rate-limiting)) |
| `CORS_ALLOWED_ORIGINS` | `https://<pages-host>` (no path, no `/` at the end) | Only the frontend may call the API |

`PORT` is not set by hand: Koyeb sets it to the exposed port
([Koyeb environment variables](https://www.koyeb.com/docs/build-and-deploy/environment-variables)).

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
(RULES R1, R2). Add no paid plan and no billing on any service
([RULES R12](RULES.md#1-non-negotiable-rules)).

| # | Step | Notes |
|---|---|---|
| O1 | Create a **Koyeb** account | Note whether sign-up asks for a card **(confirm in T-079,** D-045**)**. |
| O2 | Create a **Cloudflare** account | Pages Free: 500 builds a month, one at a time ([limits](https://developers.cloudflare.com/pages/platform/limits/)). |
| O3 | Create a **new production Gemini key** in Google AI Studio | Separate from the development key ([SECURITY §1](SECURITY.md#1-handling-the-gemini-api-key)); same free-tier project rules. |
| O4 | Create a GitHub **personal access token (classic)** with only `write:packages`, for pushing from the Mac | GHCR accepts only classic tokens ([GitHub docs](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)). Untick `repo` if GitHub pre-selects it. Set an expiry date. |
| O5 | Create a second classic token with only `read:packages`, for Koyeb | Give it an expiry date too, and note it: Koyeb stops pulling when it expires. |
| O6 | Enter the Gemini key and the read token in Koyeb (§3.3) | Typed into Koyeb's forms only, never into a chat, file, or commit. |

## 3. First Deployment

### 3.1 Before you start

1. `main` is up to date, the working tree is clean, and CI passed.
2. The vector store is ingested and current
   ([DEVELOPMENT §6](DEVELOPMENT.md#6-ingestion-planned-available-from-m1)).
3. Colima is running: `colima start --vm-type vz --vz-rosetta`.

### 3.2 Build and push the API image

From the repo root, build and check the image as in
[DEVELOPMENT §3.1](DEVELOPMENT.md#31-api-container-image-t-076) (local run with
`--memory 512m --cpus 0.1`, then `curl localhost:8001/api/health`). Then push it:

```bash
TAG=$(git rev-parse --short HEAD)
docker login ghcr.io -u <gh-user>            # password: the write token (O4)
docker tag knowledgeops-api:$TAG ghcr.io/<gh-user>/knowledgeops-api:$TAG
docker push ghcr.io/<gh-user>/knowledgeops-api:$TAG
docker logout ghcr.io                          # don't leave the write token stored
```

- A first push creates a **private** package
  ([GitHub docs](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)).
  On GitHub, check under *Your profile → Packages → knowledgeops-api* that it says
  **Private**. Never make it public: the image holds the vector store.
- Container registry storage and transfer are currently free, with at least a
  month's notice before that changes; without a payment method, usage over a quota
  is blocked rather than charged
  ([GitHub billing](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-packages/about-billing-for-github-packages)).
- Always push a commit-hash tag, never only `latest`: the tags are what rollback uses
  (§5).

### 3.3 Create the Koyeb service

In the Koyeb control panel
([prebuilt images](https://www.koyeb.com/docs/build-and-deploy/prebuilt-docker-images)):

1. **Secrets:** create a secret named `GEMINI_API_KEY` holding the production key (O3)
   ([Koyeb secrets](https://www.koyeb.com/docs/reference/secrets)).
2. **Create a Web Service** → *Docker image* → `ghcr.io/<gh-user>/knowledgeops-api:<tag>`.
   Turn on **Private image** and create a **registry secret** for `ghcr.io` with
   your GitHub user name and the read token (O5)
   ([registry secrets](https://www.koyeb.com/docs/build-and-deploy/private-container-registry-secrets)).
3. **Instance:** *Free*. **Region:** Frankfurt or Washington, D.C. (the only two for
   the Free Instance, [instances](https://www.koyeb.com/docs/reference/instances)).
4. **Environment variables:** the four in §1.1. For now set `CORS_ALLOWED_ORIGINS`
   to `http://localhost:5173` (a valid placeholder); it is changed in §3.5.
5. **Exposed ports:** port `8000`, HTTP, public, path `/`
   ([exposing a service](https://www.koyeb.com/docs/build-and-deploy/exposing-your-service)).
6. **Health check:** HTTP, port `8000`, path `/api/health`, **grace period 120 s**
   ([health checks](https://www.koyeb.com/docs/run-and-scale/health-checks)). The
   default grace period is 5 s, but the server took 30–64 s to start at 0.1 CPU
   ([D-047](DECISIONS.md#d-047-api-container-image-built-locally)); a shorter grace
   period could restart it before it is ready.
7. **Deploy.** When it is healthy, note its address (`<api-host>`, in the form
   `<app>-<org>-<hash>.koyeb.app`) and check
   `curl https://<api-host>/api/health` returns `{"status":"ok"}`.

If it doesn't start, read the service's logs in Koyeb: a bad setting or a store that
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

1. In Koyeb, set `CORS_ALLOWED_ORIGINS=https://<pages-host>` and redeploy the
   service. Variable changes take effect only with a new deployment.
2. Open `https://<pages-host>` and ask one README demonstration question.
3. Run the checks in §8. The full smoke test, cold-start timing, and security review
   are T-079.

## 4. Updating

### 4.1 After a code change or re-ingestion (API)

Koyeb doesn't redeploy when an image changes in the registry
([prebuilt images](https://www.koyeb.com/docs/build-and-deploy/prebuilt-docker-images)).

1. Merge to `main`, then re-ingest if the sources changed.
2. Build, check, and push a new tag (§3.2).
3. In Koyeb, edit the service's image to the new tag and deploy.
4. Run §8.

The image carries both the code and the vector store, so a re-ingestion without a
code change still needs a new image. Tag it with the current commit hash and add a
suffix if that tag already exists (for example `<tag>-r2`), so old tags stay
unchanged for rollback.

### 4.2 Frontend

Merging to `main` builds and deploys the frontend automatically. If the API's
address changes, update `VITE_API_BASE_URL` in Pages and retry the latest
deployment: the variable is read only at build time.

## 5. Rolling Back

- **API:** Koyeb keeps each deployment as an unchanged revision
  ([services](https://www.koyeb.com/docs/reference/services)), but its docs don't
  describe a rollback button. Roll back by setting the service's image to the
  previous working tag (§4.1, step 3) and deploying. Keep at least the last two
  working tags in the registry.
- **Frontend:** *Pages project → Deployments →* (⋯) *→ Rollback to this deployment*
  on the last good production deployment
  ([rollbacks](https://developers.cloudflare.com/pages/configuration/rollbacks/)).
  Preview deployments can't be rollback targets.
- After a rollback, run §8 and record what happened in [MEMORY.md](MEMORY.md).

## 6. Rotating the Gemini Key

Do this on a schedule, when someone who saw the key leaves, or at once if it leaked
(then follow [SECURITY §2](SECURITY.md#2-if-the-api-key-leaks) as well).

1. Create a new key in Google AI Studio (O3).
2. In Koyeb, edit the `GEMINI_API_KEY` secret with the new value and redeploy the
   service (**confirm in T-079** whether a secret change needs the redeploy; doing it
   is harmless).
3. Ask one question on the live site to check the new key works.
4. Revoke the old key in Google AI Studio.
5. Record the date in [MEMORY.md](MEMORY.md), never the key.

Rotate the GitHub read token (O5) the same way, before it expires: create a new
one, update Koyeb's registry secret, redeploy, then delete the old token.

## 7. Taking the Site Down

- **Quickly (reversible):** **pause** the Koyeb service. Its deployments stop and it
  handles no traffic ([services](https://www.koyeb.com/docs/reference/services));
  the page still loads but every question gets an error message. Resume it to bring it back.
- **Fully:**
  1. Delete the Koyeb service, then its secrets (`GEMINI_API_KEY` and the registry
     secret).
  2. Delete the Pages project: *Settings → General → Delete project*
     ([Git integration](https://developers.cloudflare.com/pages/get-started/git-integration/)).
     Cloudflare's docs show no way to pause a Pages site.
  3. Revoke the production Gemini key and both GitHub tokens.
  4. Optionally delete the `knowledgeops-api` package on GitHub.
  5. Record it in [MEMORY.md](MEMORY.md).

If personal data or unapproved content was ingested, take the API down first, then
follow [SECURITY §3](SECURITY.md#3-if-personal-data-or-unapproved-content-is-ingested).

## 8. Checks After Each Deployment

No Gemini call except step 4, which asks one question (owner's approval, within the
D-029 budget).

1. `curl https://<api-host>/api/health` returns `{"status":"ok"}`.
2. `curl -sI https://<pages-host>` shows `content-security-policy` with
   `connect-src https://<api-host>`, and `strict-transport-security`.
3. The page loads with no errors in the browser console (a CSP error means a
   wrong `VITE_API_BASE_URL`).
4. One question gets an answer with sources.
5. The Koyeb logs show one metadata line per request and no question text
   ([RULES R5](RULES.md#1-non-negotiable-rules)).
