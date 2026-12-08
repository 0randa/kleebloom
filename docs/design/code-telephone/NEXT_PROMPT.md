# Prompt for the next model

Paste everything below the line into a fresh session started in `/Users/andy/projects/kleebloom`.

---

You're picking up the design of **Code Telephone** and turning it into an implementation plan.

Code Telephone is a multiplayer Python game. One player writes code, the next describes it in plain English, the next rebuilds the code from that description alone, and at the end a reveal traces each chain. It's being merged into **Kleebloom**, a LeetCode tracker where solving problems grows a hand-drawn garden keyboard. Code Telephone will be a minigame under a new **Telephone** tab.

## Ground rules (Andy's, not up for debate)
- **Don't write product code in this repo.** Andy implements. Your job is to plan and review. You may write files under `docs/`. Branch first and commit only when asked.
- The UI should look like Kleebloom. The UX takes its cues from issac-structs (`/Users/andy/projects/issac-structs`).
- Players join with a guest nickname. No account is needed.
- Zeus's Windows-desktop UI is dropped.
- Avoid AI-slop tells: no pill eyebrows, no ALL-CAPS labels, no "A · B · C" meta strings, no rows of identical cards. Each screen gets exactly one offset-shadow primary.

## What exists
- **Design spec:** `docs/design/code-telephone/`. Read `README.md` first, then the five `*.dc.html` boards (Lobby, Waiting room, Write, Describe, Reveal). They're canvas-format files, so read them as a spec rather than opening them in a browser.
- The live canvas, which is the source of truth: https://claude.ai/artifact/TDZdehVUfxtx6BfEW25fML. It needs Andy's claude.ai sign-in. If you have the claude-artifacts tools, slug `d44ea3f9-20e4-471a-a230-9fc26669b103`.
- **Kleebloom:**
  - Frontend: React 19, Vite, Tailwind 4, react-router 7, CodeMirror via `@uiw/react-codemirror`.
  - Reusable pieces: `frontend/src/components/NavBar.tsx`, `CodeEditor.tsx`, `Key.tsx`, `TestResults.tsx`, `ProgressBar.tsx`.
  - Backend: FastAPI-style routers in `backend/routers/` with SQL in `backend/queries/`. Python code already runs on submissions, see `routers/submissions.py`.
- **Code Telephone source:** `/Users/andy/projects/trainee-zeus-26t1`, a Next.js app with `app/`, `lib/`, `backend/`, `sql/` and `tests/`. Read its `AGENTS.md` and `README.md` first. The game logic (rooms, seat rotation, rounds, timers, reconnect) lives there.
- **Reveal playback reference:**
  - `issac-structs/client/src/visualiser/Transport.tsx` and `playback.ts` for the transport controls.
  - `useNarration.ts` and `CodePanel.tsx` for the aria-live narration.

## Your task
1. **Read before you plan.** Map Zeus's game flow and data model: room, players, seats, chain, rounds, submissions, timers, reconnect. Find out how its realtime layer works (websocket, polling, or something else) and how it runs or compares code.
2. **Write `docs/design/code-telephone/IMPLEMENTATION_PLAN.md`** for Andy. It should cover:
   - The architecture: whether the game logic moves into Kleebloom's backend or stays a separate service, and how realtime works with Kleebloom's FastAPI backend. Recommend one option and give the trade-off in a line or two.
   - For each board, the React page or component it becomes. Say which existing Kleebloom component it reuses and which new one it needs. For example, the Write round reuses `CodeEditor`, and Reveal needs a `Transport` modelled on issac-structs.
   - New API routes, SQL tables and queries, written in the style of the existing `backend/queries/*.sql`.
   - Guest nicknames: how a guest session coexists with Kleebloom's token auth (`frontend/src/auth/`, `backend/routers/auth.py`) without needing an account.
   - The reveal's "test" step: how both versions are run on the same input safely. Reuse the submission runner if it fits.
   - Ordered milestones Andy can ship one at a time, each with how to test it.
3. **Close the open design items.** List each one with a recommendation and leave the call to Andy:
   - Contrast of the white room-code letters on the key art.
   - The waiting room's player tiles reading as a row of identical cards.
   - No confirm or undo on Remove player.
   - The round timer can't be extended (WCAG 2.2.1).
   - Reveal is about 1170px tall at the final step.
4. **Run the review passes that didn't run last time.** `ux-ui-audit` needs a live page, so use it only if Andy signs in to the canvas in the browser pane or a local build exists. Also run the `ui-ux-behaves` review. Report what you could check and what you couldn't.

## Done means
- `IMPLEMENTATION_PLAN.md` is written, grounded in real file paths from both repos, and nothing in it is guessed. Mark unknowns as questions for Andy.
- The open items have recommendations.
- Your reply to Andy covers what you found, the architecture you recommend, and the questions only he can answer.
