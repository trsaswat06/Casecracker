import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "./auth";
import Layout from "./components/Layout";
import { Alert, Button, Loading } from "./components/ui";
import Library from "./pages/Library";
import { Login, Register } from "./pages/SignIn";

// The charts are the heaviest part of the app, so they load with the first case.
const Workspace = lazy(() => import("./pages/Workspace"));
const Result = lazy(() => import("./pages/Result"));

function AdminHome() {
  return (
    <div className="max-w-[60ch] space-y-2 py-10">
      <h1 className="text-2xl">Administrator account</h1>
      <p>You are logged in. The administrator screens arrive in phase 3 of the project.</p>
    </div>
  );
}

function NotFound() {
  return (
    <div className="space-y-2 py-10">
      <h1 className="text-2xl">Page not found</h1>
      <p>Check the address, or go back to the case library from the menu above.</p>
    </div>
  );
}

export default function App() {
  const { user, state, restore } = useAuth();
  if (state === "loading") return <Loading what="Opening CaseCracker" />;
  if (state === "offline") {
    return (
      <div className="mx-auto max-w-xl p-6">
        <Alert action={<Button onClick={restore}>Try again</Button>}>
          CaseCracker cannot reach its server right now. If it has been idle, it can take a minute to start.
        </Alert>
      </div>
    );
  }
  if (!user) {
    return (
      <Routes>
        <Route path="/register" element={<Register />} />
        <Route path="*" element={<Login />} />
      </Routes>
    );
  }
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route element={<Layout />}>
          {user.role === "ADMIN" ? (
            <Route path="*" element={<AdminHome />} />
          ) : (
            <>
              <Route path="/" element={<Navigate to="/cases" replace />} />
              <Route path="/login" element={<Navigate to="/cases" replace />} />
              <Route path="/register" element={<Navigate to="/cases" replace />} />
              <Route path="/cases" element={<Library />} />
              <Route path="/attempts/:attemptId/result" element={<Result />} />
              <Route path="/attempts/:attemptId/:step?" element={<Workspace />} />
              <Route path="*" element={<NotFound />} />
            </>
          )}
        </Route>
      </Routes>
    </Suspense>
  );
}
