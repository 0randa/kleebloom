# Kleebloom frontend

Follow the [local setup](../README.md) to start the API. From this directory,
run `npm ci` and `npm run dev`. Vite proxies `/api` requests to port 8000.

Start at `src/App.tsx` for routes. Each screen in `src/pages/` calls feature
functions in `src/api/`, which share the client in `src/api/client.ts`.
See the [architecture walkthrough](../docs/ARCHITECTURE.md) for an example.

Run `npm run lint` and `npm run build` before submitting changes.
