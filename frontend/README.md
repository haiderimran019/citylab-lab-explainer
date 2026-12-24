# Front end

The CityLab page: React, TypeScript, Vite and Tailwind. It shows what the API sends and never decides a status itself.

```bash
npm ci
npm run dev      # expects the backend on http://localhost:8000
npm test         # the whole app against a mock API
npm run lint
npm run build
```

To work without the backend, copy `.env.example` to `.env.local` and set `VITE_USE_MOCKS=true`.

| Folder | What is in it |
|---|---|
| `src/api.ts` | The only file that talks to the network |
| `src/types.ts` | API types, copied from [the contract](../documents/CONTRACT.md) |
| `src/components/` | `layout`, `report`, `chat`, `upload` and small `ui` parts |
| `src/lib/` | Hooks, number formats, and `i18n.ts` with every English and Urdu label |
| `src/mocks/` | Canned API answers, used by the tests and by mock mode |
