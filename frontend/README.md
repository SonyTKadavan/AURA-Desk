# AURA Desk Frontend

React + TypeScript + Vite frontend for AURA Desk AI-Assisted Helpdesk.

## Features

- **Login Page**: Single login with role-based redirect
- **User Dashboard**: Create tickets, view KB suggestions, self-resolve
- **Engineer Dashboard**: View assigned tickets, update status
- **Admin Dashboard**: Full visibility into all tickets with ML classification details

## Tech Stack

- React 18
- TypeScript
- Vite
- axios for API calls
- react-router-dom for routing

## Getting Started

### Prerequisites

- Node.js 18+
- Backend running on http://localhost:8000

### Installation

```bash
npm install
```

### Development

```bash
npm run dev
```

This starts the dev server on http://localhost:3000 with proxy to backend.

### Build for Production

```bash
npm run build
```

## Demo Accounts

After running `scripts/seed_admin_data.py`:

| Role | Email | Password |
|------|-------|----------|
| User | user@example.com | user123 |
| Engineer | john.tech@aura-desk.com | engineer123 |
| Admin | admin@aura-desk.com | admin123 |

## Project Structure

```
frontend/
├── src/
│   ├── main.tsx              # Entry point
│   ├── App.tsx               # Router configuration
│   ├── components/           # Reusable components
│   │   ├── Layout.tsx        # Main layout with header
│   │   └── ProtectedRoute.tsx # Auth guard
│   ├── context/
│   │   └── AuthContext.tsx   # Auth state management
│   ├── pages/
│   │   ├── login/            # Login page
│   │   ├── user/             # User role pages
│   │   ├── engineer/         # Engineer role pages
│   │   └── admin/            # Admin role pages
│   ├── services/             # API services
│   │   ├── api.ts            # Axios instance
│   │   ├── auth.service.ts   # Auth API calls
│   │   └── ticket.service.ts # Ticket API calls
│   └── styles/
│       └── global.css        # Global styles
├── index.html
├── package.json
├── tsconfig.json
└── vite.config.ts
```

## API Integration

The frontend proxies `/api/*` requests to the backend (http://localhost:8000).

Key endpoints:
- `POST /api/auth/login` - User login
- `GET /api/auth/me` - Current user
- `POST /api/tickets` - Create ticket
- `GET /api/tickets` - List tickets (role-filtered)
- `POST /api/tickets/{id}/kb-suggestions` - Get KB suggestions
- `POST /api/tickets/{id}/classify-and-assign` - Trigger ML + assignment
