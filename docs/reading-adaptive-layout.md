# ULex Reading adaptive layout

Verdict: **READING ADAPTIVE LAYOUT COMPLETE**

## Scope and Git baseline

Branch `development`, HEAD `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. The working tree already contained substantial earlier-phase changes. This task changes Reading presentation only and preserves those changes. No backend, passage selection, semantic verifier, provider contract, scoring, persistence, schema or policy changes. No AI calls, live mutations, deployment, commit or push.

## Previous limitation

Reading used a rigid desktop 50/50 grid and one large question heading block. Desktop passage height was unbounded, while narrow screens used a passage-only fixed scroll cap. Dialogue speaker turns were rendered as undifferentiated paragraph text. Option markers shared the text flow and did not consistently align to the start of wrapped options.

## Adaptive strategy

`ReadingWorkspace` uses a small, bounded presentation model over existing strings. Estimated lines use characters and explicit line breaks, capped at 240. Passage/question density is short (up to 5 estimated lines), medium (6–14), or long (15+). Option density is compact, wrapped or dense. These labels select presentation only; they never change content, question IDs, ordering, selected answers or correctness.

Question demand includes instruction, question and all options. For stable navigation, width demand uses 75% of the maximum demand across the question set and 25% of the current question demand. Height mode uses the whole set's peak, so a later long question does not suddenly expand the workspace.

Actual wrapping and overflow remain browser responsibilities: density estimates do not hide, truncate or remove any content. Short classification can still scroll on a shorter desktop if actual text requires it. No AI or network request is needed for layout.

## Width rules

| Mode | Passage / question | Trigger |
| --- | --- | --- |
| Passage dominant | approximately 57 / 43 | Passage demand exceeds question demand by more than 1.35x |
| Balanced | 50 / 50 | Comparable demand, or both sides are substantial (passage >14 lines and question demand >20) |
| Question dominant | approximately 44 / 56 | Passage demand is below 0.7x question demand |

Tracks use `minmax(0, ...)`. Ratios are deliberately bounded. Both-long content gets balanced tracks rather than an extreme allocation. Large layouts are capped at 76rem; compact layouts at 62rem. The Reading page can use the existing application's wider content area while retaining the same sidebar and visual identity.

## Height and scrolling

Short exercises follow natural content height with aligned desktop cards, without a fixed-height floor. Longer desktop exercises use `max(16rem, 100dvh - 15rem)`. Each card is a flex column: fixed header, independently scrollable body, and question navigation outside the scroll body. `overflow-y: auto` shows a scrollbar only when actual content requires it.

Long passage/short question tests show passage-only scrolling at laptop/desktop sizes. Short passage/long question tests show question-only scrolling. Both long shows independent scrolling. Very short desktop heights can require both bodies to scroll; navigation remains reachable. The 16rem floor protects usability on unusually short screens, where normal page scrolling can still be necessary.

Stacked layouts use natural page scrolling. This avoids nested scroll traps on mobile or under zoom. Long mobile content can make the page tall, intentionally preserving the required passage → question → options → navigation order.

## Structure and option rendering

Passage characters, whitespace and line separators remain intact (`white-space: pre-wrap`). Confident line-start speaker labels get bold names and turn spacing. Ordinary paragraphs preserve blank lines and use a comfortable 1.85 line height. Recognizable bullet/number lines receive hanging indentation; their literal markers and wording remain unchanged. Mixed content is handled line by line. Uncertain structure falls back to plain prose. No HTML parsing or source rewriting is used.

Questions wrap naturally without truncation; long questions have extra spacing before options. Options use the same full-width native button rows and consistent padding. A/B/C/D markers have a separate, non-shrinking column aligned to the first line. Text wraps even for unusually long unbroken strings. Dense options have increased line height. Neither ellipsis nor horizontal scrolling is used.

## Viewports and navigation

Two columns are enabled at a 64rem viewport width only while the workspace container is wider than 43rem. Container queries account for space consumed by the unchanged application sidebar. Narrower containers, tablet and mobile stack in DOM reading order. The browser matrix includes 1366×768, 1920×1080, 820×1180, 390×844, 683×384 (narrow/200%-zoom-equivalent CSS viewport), and 1366×500.

The zoom-related check uses an equivalent reduced CSS viewport, not an actual browser Ctrl+plus action. Layout is driven by CSS viewport/container dimensions, so text stays readable when these dimensions narrow.

Whole-set peak demand fixes the extended workspace height across Q1–Q5. Current question affects width only through the bounded model. Passage stays mounted, with its scroll position retained. Question scrolling resets to the start on question changes. Selection remains in the existing Exercise state. Native buttons retain keyboard operation, `aria-pressed`, disabled state and visible focus outlines. Scroll regions have accessible labels and keyboard focus. Question number is announced politely.

## Validation

| Check | Result |
| --- | --- |
| Frontend regression suite | 268 passed, 21 files, 0 failures |
| New layout tests within that total | 12 passed |
| Browser content/viewport matrix | 54 combinations passed, 0 failures, 0 page errors |
| TypeScript (`tsc --noEmit`) | PASS |
| Production build | PASS |
| `git diff --check` | PASS |

The 12 new tests cover exact passage/question/option text preservation for eight fixtures, bounded width selection, dialogue/list markup with exact CRLF preservation, stable whole-set height mode, accessible selection and scroll reset/retention. Existing five-question Exercise integration tests continue to verify answer retention, submit gating and the exact evaluation payload.

The 54 real headless Chrome cases use only synthetic content and the production Reading component. They cover short/short, long/short, short/long, long/long, dialogue, prose, mixed text, an unbroken 300-character option and five-question navigation across six viewports. Assertions check no horizontal overflow, expected column behavior, reachable desktop navigation, absence of internal scrolling for short content at normal heights, fixed navigation position across five questions, and selected-answer retention while navigating back. Laptop/dialogue and mobile/mixed screenshots were inspected visually.

An initial sandbox test run could not start its parallel workers (allocation and temporary-file rename restrictions). The suite passed outside those restrictions with one worker and the existing bounded V8 pool setting. A browser check found a short-wide-screen navigation jump caused by a height exception; that exception was removed and all cases passed afterward. These are superseded by the passing final results.

The build retains the existing warning about a JavaScript bundle larger than 500 kB. This is non-blocking and outside the requested layout scope. Backend/SQL suites were not rerun because their source/contracts are untouched. Real-provider exercise acceptance is outside this presentation-only task.

## Exact task files

Production:
- `frontend/src/pages/student/Exercise.tsx` — import the new component and replace only Reading markup/page width; generation/evaluation/session logic unchanged.
- `frontend/src/components/ReadingWorkspace.tsx` — bounded density model, structure-preserving passage renderer and Reading workspace.
- `frontend/src/components/reading-workspace.css` — adaptive tracks, heights, scroll bodies, wrapping, structure spacing and focus states.

Tests and synthetic preview (not included in production build entrypoints):
- `frontend/tests/reading-adaptive-layout.test.tsx`
- `frontend/tests/reading-layout-fixtures.ts`
- `frontend/tests/reading-layout-preview.tsx`
- `frontend/tests/reading-layout-preview.html`

Report/evidence:
- `docs/reading-adaptive-layout.md`
- `docs/reading-adaptive-layout-browser.mjs`
- `docs/reading-adaptive-layout-browser.json`
- `docs/reading-adaptive-layout-evidence-redirect.cjs`
- `docs/reading-adaptive-layout-frontend-evidence.json`
- `docs/reading-adaptive-layout-tests.txt`
- `docs/reading-adaptive-layout-typescript.txt`
- `docs/reading-adaptive-layout-build.txt`
- `docs/reading-adaptive-layout-laptop.png`
- `docs/reading-adaptive-layout-mobile.png`

Earlier audit evidence is preserved; its output is redirected to this task's evidence file on the final test run. Existing uncommitted changes are not part of this task's file list.
