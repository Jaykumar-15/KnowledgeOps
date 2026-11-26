# Security Procedures

| | |
|---|---|
| **Status** | Draft v0.1 (Phase 4, T-012) |
| **Last updated** | 2026-11-20 |
| **Related docs** | [ARCHITECTURE.md](ARCHITECTURE.md) · [RULES.md](RULES.md) · [DESIGN.md](DESIGN.md) · [DATA_SOURCES.md](DATA_SOURCES.md) |

This document owns the **security procedures**: what to do, step by step. The security
**design** (how the system is protected) is in
[ARCHITECTURE §7](ARCHITECTURE.md#7-security-and-data-authorization) and is not
repeated here.

---

## 1. Handling the Gemini API Key

- The key lives **only** in the local `.env` file, which is git-ignored
  ([RULES R1](RULES.md#1-non-negotiable-rules)). `.env.example` lists setting names
  without values.
- **Never** put the key in code, commits, issues, chat messages, screenshots, or logs.
- **Never paste the key into an AI assistant** (including Claude Code). Assistants must
  not read `.env` files ([RULES R2](RULES.md#1-non-negotiable-rules)); the Claude Code
  deny rules support this but are not a security boundary
  ([ARCHITECTURE §7.3](ARCHITECTURE.md#73-application-security)).
- Create the key in Google AI Studio. Where Google supports it, restrict the key to the
  Gemini API.
- Use **separate keys** for development and for any future real deployment.
- The project uses the free tier only ([RULES R12](RULES.md#1-non-negotiable-rules)).
  Never enable billing on the key's Google Cloud project.
- Only the project owner holds the key. Anyone else running the project creates their
  own key.

## 2. If the API Key Leaks

A key is leaked if it has appeared anywhere outside your local `.env` file: a commit,
a screenshot, a chat, a log, or a shared file.

1. **Revoke the key immediately** in Google AI Studio. This is the real fix.
2. **Create a new key** and put it in your local `.env`.
3. **If it was committed to git, don't rewrite history.** Force-pushing `main` is not
   allowed ([RULES R6](RULES.md#1-non-negotiable-rules)), and the old key is already
   compromised. Revoking it is what protects you.
4. **Check usage and billing** in Google for activity you don't recognize.
5. **Record the incident** in [MEMORY.md](MEMORY.md): date, what happened, and what was
   changed. **Never record the key itself.**

## 3. If Personal Data or Unapproved Content Is Ingested

Applies when prohibited personal information ([RULES R4](RULES.md#1-non-negotiable-rules))
or content from a source that is not listed (or is Removed) in
[DATA_SOURCES.md](DATA_SOURCES.md), or content that required signing in, is found in the
project.

1. **Stop the backend** so no further answers can use it.
2. **Remove the content and its chunks**, following
   [DESIGN §8.3](DESIGN.md#83-removal-and-retention).
3. **Record the incident without copying the data:** `doc_id`, date, reason category,
   and what was removed.
4. **Inform the source owner** if university data was involved. The university's
   official contact for reporting data incidents is **to be confirmed**.
5. Restart only after the removal is verified.

## 4. Reporting a Security Problem

- Report security problems **privately and directly to the project owner**.
- Don't post details in public places (public issues, forums, or chats).
- Never include API keys or personal data in a report. Describe where the problem is
  instead.

## 5. Dependencies

- New dependencies need a justification, and lock files (`uv.lock`,
  `package-lock.json`) are committed ([RULES §7](RULES.md#7-dependencies)).
- **Owner action:** enable **Dependabot alerts** in the GitHub repository settings, so
  GitHub warns about vulnerable dependencies.
- Before each milestone review, run a dependency vulnerability check (for example
  `npm audit` for the frontend and `pip-audit` for the backend). The commands are added
  in Phase 5 (`docs/DEVELOPMENT.md`).

## 6. Checklist Before Every Commit

- [ ] Reviewed `git status` and the diff.
- [ ] No `.env` files and no API keys or other secrets.
- [ ] Nothing from `data/raw/`, `data/processed/`, or `chroma_db/`.
- [ ] No personal data, including in tests, fixtures, and evaluation questions.
- [ ] No question, answer, or prompt content added to logs
      ([RULES R5](RULES.md#1-non-negotiable-rules)).

The full commit rules are in [RULES §4](RULES.md#4-git).
