# Alcateia Frontend

React, TypeScript, Vite, and Tailwind CSS frontend served by the API at `/app`.

- `src/App.tsx` composes the preview application.
- `src/screens/` contains screen-level components.
- `src/features/` contains feature components, hooks, and demonstration data.
- `src/index.css` defines the global styles and Tailwind theme.
- `vite.config.ts` builds assets with `/app/` as the public base path.

This frontend is a demonstrative preview: authentication, feed, store, and
settings use local sample data and do not persist or call the backend.

Run `pnpm typecheck` and `pnpm build` from this directory to validate changes.
