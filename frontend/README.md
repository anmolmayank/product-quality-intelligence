# PQI frontend

The Product Quality Intelligence frontend will provide the web interface for
reviewing product defects, warranty claims, support tickets, and quality
investigations.

## Technology

- React 19 and TypeScript
- Vite
- Ant Design
- Recharts
- TanStack Query
- Axios
- React Router

## Local development

From this directory, copy the example environment file, install the declared
dependencies, and start Vite:

```sh
cp .env.example .env
npm install
npm run dev
```

Create a production build or run ESLint with:

```sh
npm run build
npm run lint
```

## Environment

Vite reads frontend environment variables from `.env` files. Set
`VITE_API_BASE_URL` to the backend API root. The example uses the local PQI
backend at `http://127.0.0.1:8000/api/v1`; adjust it when the backend runs at a
different address.
