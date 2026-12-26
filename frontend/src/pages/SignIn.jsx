import { useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../auth";
import { Logo } from "../components/Layout";
import { Alert, Button, Field } from "../components/ui";

function SignIn({ title, action, fields, submitLabel, busyLabel, footer }) {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await action(Object.fromEntries(new FormData(event.currentTarget)));
    } catch (e) {
      setError(e);
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="flex flex-col justify-between gap-10 bg-brand-dark px-6 py-8 text-white sm:px-12 lg:py-12">
        <Logo />
        <div className="max-w-xl">
          <p className="font-display text-3xl leading-tight font-bold tracking-tight text-balance sm:text-5xl">
            The café is full, but its profit has{" "}
            <span className="highlighter text-ink">more than halved</span>. Why?
          </p>
          <p className="mt-5 max-w-[52ch] text-lg text-brand-soft">
            Read the evidence, work through the data, test a plan and defend your recommendation. You get a score out of
            100, with feedback on every part.
          </p>
        </div>
        <p className="text-sm text-brand-soft">All companies, people and figures are fictional.</p>
      </div>
      <main className="flex items-center px-6 py-10 sm:px-12">
        <form onSubmit={submit} className="mx-auto w-full max-w-sm space-y-5">
          <h1 className="text-3xl">{title}</h1>
          {error && <Alert>{error.message}</Alert>}
          {fields.map(({ name, label, hint, ...input }) => (
            <Field key={name} label={label} hint={hint} error={error?.fields?.[name]}>
              {(props) => <input name={name} required {...input} {...props} />}
            </Field>
          ))}
          <Button type="submit" busy={busy} className="w-full">
            {busy ? busyLabel : submitLabel}
          </Button>
          <p>{footer}</p>
        </form>
      </main>
    </div>
  );
}

const link = "font-semibold text-brand underline underline-offset-4";

export function Login() {
  const { login } = useAuth();
  return (
    <SignIn
      key="login"
      title="Log in"
      action={login}
      submitLabel="Log in"
      busyLabel="Logging in…"
      fields={[
        { name: "email", label: "Email", type: "email", autoComplete: "username" },
        { name: "password", label: "Password", type: "password", autoComplete: "current-password" },
      ]}
      footer={<>New here? <Link className={link} to="/register">Create an account</Link></>}
    />
  );
}

export function Register() {
  const { register } = useAuth();
  return (
    <SignIn
      key="register"
      title="Create your account"
      action={register}
      submitLabel="Create account"
      busyLabel="Creating account…"
      fields={[
        { name: "name", label: "Name", autoComplete: "name", minLength: 2, maxLength: 80,
          hint: "Other students will see this name." },
        { name: "email", label: "Email", type: "email", autoComplete: "username" },
        { name: "password", label: "Password", type: "password", autoComplete: "new-password", minLength: 8,
          hint: "At least 8 characters, with a letter and a number." },
      ]}
      footer={<>Already registered? <Link className={link} to="/login">Log in</Link></>}
    />
  );
}
