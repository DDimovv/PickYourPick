# PickYourPick Frontend

React TypeScript frontend for the PickYourPick Dota 2 recommendation system.

```powershell
npm ci
npm run lint
npm run build
npm run dev
```

The API base URL is controlled by `VITE_API_BASE_URL`.

- Local Vite uses `VITE_API_BASE_URL` from the active env file.
- Docker/Kubernetes build: `/api`
