# Code Telephone: design mock

These are mockups of Code Telephone running inside Kleebloom as a minigame. In the game, one player writes code, the next describes it, the next rebuilds it from that description, and at the end a reveal traces each chain.

This folder is an export of the private claude.ai Design canvas ([link](https://claude.ai/artifact/TDZdehVUfxtx6BfEW25fML), sign-in needed). It's here so agents and teammates who can't open the canvas can still read it. The canvas is the source of truth. If you change the design there, export it here again.

## Boards

| File | Screen | What's on it |
|---|---|---|
| `Main.dc.html` | 1. Lobby | Nickname (guest, no account needed), Start a new room, join with a 4-letter room code (the letter tiles are Kleebloom key art), and an example chain |
| `WaitingRoom.dc.html` | 2. Waiting room | Room code, Copy invite link, players (host, a player reconnecting, Remove), the host's settings (rounds, time per round, prompt on or off), Start the game |
| `Write.dc.html` | 3. Write round | The prompt, the code editor, the timer, round progress, who has handed in, Hand it in |
| `Describe.dc.html` | 4. Describe round | The previous player's code (read-only), a plain-English description box with a character count, Hand it in |
| `Reveal.dc.html` | 5. Reveal (interactive) | Pick whose chain to follow. Step through Round 1–4, then the test (both versions run on one input). Playback controls (start, previous, play/pause/replay, next, skip to result, step slider, speed), plus a narration line that is read aloud by screen readers via `aria-live` |

`canvas.json` holds the canvas layout (board positions and titles).

## How to read these files

- They use the Design canvas format, not plain HTML. Because `<x-dc>`, `{{holes}}`, `<sc-for>`/`<sc-if>` and `support.js` only exist in the canvas runtime, a browser won't render the files properly. Read them as a spec: every style is inline, and all the copy is literal text.
- Reveal's state machine (chain, step, playing, speed) and its sample data are in the `<script type="text/x-dc">` block at the bottom of `Reveal.dc.html`.
- Images point at the real Kleebloom assets:

  | Asset | Used for |
  |---|---|
  | `keys/*_key.png` | room-code tiles |
  | `shop_items/flower_1.png` | mango's avatar |
  | `shop_items/flower_2.png` | pixel's avatar |
  | `shop_items/flower_3.png` | sam's avatar |
  | `shop_items/flower_5.png` | juno's avatar |

## Visual rules

- **Colours:**

  | Token | Hex |
  |---|---|
  | Ground | `#f8fafc` |
  | Ink | `#0f172a` |
  | Text | `#334155` / `#475569` |
  | Call-to-action fill | `#4d7c0f`, white text |
  | Done / handed in | `#3f6212` |
  | Broke / remove | `#b91c1c` |
  | Input borders | `#64748b` |

- **Primary action:** 2px ink border plus a `3px 3px 0 #0f172a` offset shadow, on one primary action or card per screen only.
- **Fonts:** system sans with weight-900 headings. Gaegu is used only for words players write and for margin notes. Code is monospace.
- **Things to avoid** (Andy's rule): pill eyebrows, ALL-CAPS labels, "A · B · C" meta strings, rows of identical cards.

## Example chain (the same one on every board)

1. mango writes `sorted(set(xs))[-2]` for the prompt "second-largest number in a list, ignoring repeats".
2. pixel describes it as "takes a list of numbers and gives back the second biggest one", which drops "ignoring repeats".
3. sam rebuilds it as `nums.remove(max(nums)); return max(nums)`.
4. On `f([5, 5, 3])` the original gives 3 and the rebuild gives 5.

## Review status

The boards went through these passes: anti-slop, design-critique, ux-copy and accessibility-review (WCAG 2.1 AA), plus a code-read ui-review. Two passes have not run yet:

- `ux-ui-audit`, because it needs a live page and the canvas is behind a sign-in.
- `ui-ux-behaves`.

Open items:

- Contrast of the white room-code letters on the key art hasn't been measured.
- The waiting room's player tiles still look like a row of identical cards.
- Remove player has no confirmation or undo.
- The round timer can't be extended (WCAG 2.2.1). That may be acceptable for a party game; Andy to decide.
- Reveal grows to about 1170px tall at the last step.
