import { useState, type FormEvent } from "react";
import { login, type Session } from "./api";
import Hazel from "./Hazel";

export default function Login({ onLogin, notice }: { onLogin: (s: Session) => void; notice: string }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(notice);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      onLogin(await login(username, password));
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  const input = "mt-1 w-full rounded-lg border border-moss/50 bg-white px-3 py-2.5 text-base";
  return (
    <main className="grid min-h-full place-items-center px-5 py-10">
      <div className="w-full max-w-sm">
        <Hazel busy={busy} className="w-28" />
        <h1 className="mt-5 text-3xl leading-tight font-bold text-balance">
          Hi, I'm Hazel. I keep your receipts at Expense Tracker.
        </h1>
        <p className="mt-2 text-moss">Sign in and ask me where the money went.</p>
        <form onSubmit={submit} className="mt-7 space-y-4">
          <label className="block text-sm font-medium">
            Username
            <input className={input} value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoCapitalize="none" autoFocus required />
          </label>
          <label className="block text-sm font-medium">
            Password
            <input className={input} type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
          </label>
          {error && <p role="alert" className="text-sm text-alert">{error}</p>}
          <button disabled={busy} className="w-full rounded-lg bg-pine px-4 py-2.5 font-semibold text-white hover:bg-pine-deep disabled:opacity-60">
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </div>
    </main>
  );
}
