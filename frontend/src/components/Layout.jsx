import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../auth";
import { Alert, Button } from "./ui";

export function Logo() {
  return (
    <span className="flex items-center gap-2 font-display text-lg font-extrabold tracking-tight">
      <img src="/favicon.svg" alt="" className="size-7" />
      CaseCracker
    </span>
  );
}

export default function Layout() {
  const { user, logout } = useAuth();
  const [error, setError] = useState(null);
  const signOut = () => logout().catch((e) => setError(e.message));

  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-20 focus:bg-surface focus:p-3">
        Skip to content
      </a>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2">
          <Link to="/" className="rounded py-1">
            <Logo />
          </Link>
          {user.role === "STUDENT" && (
            <nav aria-label="Main">
              <NavLink
                to="/cases"
                className="inline-flex min-h-11 items-center border-b-2 border-transparent px-1 font-semibold text-muted hover:text-ink aria-[current=page]:border-brand aria-[current=page]:text-ink"
              >
                Cases
              </NavLink>
            </nav>
          )}
          <div className="ml-auto flex items-center gap-4">
            <span className="hidden max-w-48 truncate text-sm text-muted sm:block">{user.name}</span>
            <Button look="quiet" onClick={signOut}>
              Log out
            </Button>
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-7xl px-4 py-6 sm:py-8">
        {error && <Alert>{error}</Alert>}
        <Outlet />
      </main>
    </>
  );
}
