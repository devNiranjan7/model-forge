# ModelForge Frontend

The ModelForge frontend is a Next.js application that provides the user-facing workspace for exploring datasets, preparing data, training and tuning models, evaluating and comparing experiments, and generating predictions.

## Requirements

- Node.js and npm
- A running ModelForge backend
- Clerk application credentials

## Setup

From this directory, install dependencies:

```bash
npm install
```

Create `frontend/.env.local` with the frontend API URL and Clerk configuration:

```dotenv
SITE_URL=https://your-production-domain.com
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=your-clerk-publishable-key
CLERK_SECRET_KEY=your-clerk-secret-key
NEXT_PUBLIC_CLERK_SIGN_IN_URL=/sign-in
NEXT_PUBLIC_CLERK_SIGN_UP_URL=/sign-up
NEXT_PUBLIC_CLERK_SIGN_IN_FALLBACK_REDIRECT_URL=/dashboard
NEXT_PUBLIC_CLERK_SIGN_UP_FALLBACK_REDIRECT_URL=/dashboard
```

Set `SITE_URL` to the canonical production origin; it is used to generate `sitemap.xml`. Use the corresponding values from your Clerk application. Keep secret keys out of `NEXT_PUBLIC_` variables and never commit `.env.local`.

## Run locally

Start the backend first, then run the frontend:

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The dashboard is protected by Clerk and requires a signed-in user.

## Available scripts

| Command | Description |
|---|---|
| `npm run dev` | Start the Next.js development server |
| `npm run build` | Create a production build |
| `npm run start` | Serve the production build |
| `npm run lint` | Run ESLint |

## Application structure

- `app/page.js` — Public landing page
- `app/dashboard/` — Dataset, training, tuning, evaluation, experiment, and prediction workspace
- `app/sign-in/` and `app/sign-up/` — Clerk authentication pages
- `lib/api.js` — Authenticated requests to the backend API

See the repository [README](../README.md) for full-stack setup and backend configuration.
