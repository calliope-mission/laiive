# Frontend

Vite, React 18 and strict TypeScript, tested with vitest and jsdom. The root `CLAUDE.md` says what the app is for. This file holds only what is specific to this folder.

## Commands

Run from `frontend`.

- Dev server: `npm run dev`. `vite.config.ts` sets port 8081 and refuses any other, so it takes no flag.
- Checks: `npm run typecheck`, `npm run lint`, `npm test`, `npm run build`. Plain `tsc --noEmit` checks nothing: the root `tsconfig.json` only points at the two real projects.
- One test file: `npx vitest run src/chat/Chat.header.test.tsx`.

## Layout

- Five feature folders under `src/`: `chat/`, `admin/`, `pro/`, `auth/`, `account/`. Each holds its pages, its components and its tests. The API calls only one feature makes are in that feature's `api/` folder: `chat/api/`, `admin/api/`, `pro/api/`.
- `admin/` has two more folders, and neither imports the other. `tabs/` holds the number tabs (usage, AI, experiments, product, problems) with their maths and fixtures. `reviews/` holds the Reviews tab, the list of review sets (`reviews.ts`) and every review screen, the sweep reports included. The shell (`AdminConsole.tsx`), `strings.ts` and `ui.tsx` stay at the top.
- Shared folders: `components/` (the primitives in `ui/`), `api/` (the gateway client, the stream parser and every call two features make), `lib/`, `hooks/`, `i18n/`, `styles/`.
- `test/`: helpers only. `setup.ts` runs before every test, `renderWith.tsx` wraps a screen in the three providers, `contrast.ts` is the contrast maths and the token reader that three tests share.
- Top of `src/`: `App.tsx` holds every route and is the one file that imports from every feature. Beside it `main.tsx`, `env.ts` and `index.css`.

## Conventions

- A file used by one feature lives in that feature. When a second feature needs it, it moves to a shared folder. A feature never imports another feature (`openspec/specs/repo-structure/spec.md`).
- A test sits beside the file it tests and starts with its name: `GenreChips.tsx`, `GenreChips.test.tsx`. When one file has several tests, a word in the middle tells them apart: `Chat.header.test.tsx`, `Chat.map.test.tsx`.
- `@/` is `src/`. `@shared/protocol` is the wire types and `@evals/` is the retriever's `evals/` folder: the two folders outside `frontend/` that the build reads.
- Every string a reader sees goes through `i18n/translations.ts`, in five languages: en, es, it, ca, fr. The admin console is the exception: English only, in `admin/strings.ts`.
- A call to the backend goes through `apiFetch` in `api/client.ts`, which adds the session token. Supabase is called directly only where a database policy already decides who may read or write: sign-in, a person's own rows, an organisation's rows, image uploads.
- An icon is `<Icon name="...">`: a reference into the sprite `components/icons.svg`, which `IconSprite` puts in the page once, in `App.tsx`.

## Traps

- Nothing checks the path in a `vi.mock("@/...")`. After a file moves, a mock that still names the old path mocks nothing and raises nothing, and the test can still pass. Search for the old path in quotes.
- Many tests replace a whole module with a short stub: `@/api/organizations`, `@/api/profile`, `@/api/savedEvents`, `@/components/AuthProvider`. A new export that a page under test reads is missing from those stubs. Add it to each stub, or put it in a module no test replaces, which is why `lib/seatLabel.ts` is a file of its own.
- Three tests read CSS by a path from the package root (`src/index.css`, `src/styles/live-accents.css`). They pass only when vitest runs from `frontend/`, and they break if those two files move.
- `env.ts` throws at start when a `VITE_*` key is missing. The tests get fake values from `vitest.config.ts`. The app needs `frontend/.env`, a copy of `.env.example`.
- `chat/MapView.tsx` is loaded on demand, because the map library is about 1 MB. A test that opens the map replaces the module.
- `tailwind.config.ts` replaces Tailwind's type scale with its own: `text-md` exists, a stock size outside the list does not. Keep the t-shirt names: `tailwind-merge` reads any other `text-<word>` as a colour and drops it.
- The chat and the promoter's submit page each have their own message type: `ChatMessage` in `chat/api/chat.ts`, `SubmissionMessage` in `pro/api/push.ts`. They look alike, and neither feature may import the other's.
