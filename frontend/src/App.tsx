import { useCallback, useEffect, useState } from "react";
import { ApiError, getOverview, getProviders, type Overview, type Provider, type ProviderName, type Session } from "./api";
import Chat from "./Chat";
import ConnectDialog from "./ConnectDialog";
import Login from "./Login";
import OverviewPanel from "./OverviewPanel";

const STORAGE_KEY = "expense-tracker-session";

function storedSession(): Session | null {
  try {
    return JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "null");
  } catch {
    return null;
  }
}

export default function App() {
  const [session, setSession] = useState<Session | null>(storedSession);
  const [notice, setNotice] = useState("");

  function signIn(next: Session) {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    setSession(next);
  }
  const signOut = useCallback((message = "") => {
    sessionStorage.removeItem(STORAGE_KEY);
    setNotice(message);
    setSession(null);
  }, []);

  return session ? (
    <Workspace session={session} onSignOut={signOut} />
  ) : (
    <Login onLogin={signIn} notice={notice} />
  );
}

function Workspace({ session, onSignOut }: { session: Session; onSignOut: (message?: string) => void }) {
  const [providers, setProviders] = useState<Provider[]>([]);
  const [provider, setProvider] = useState<ProviderName>("groq");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState("");
  const [connecting, setConnecting] = useState(false);

  /** Expired sessions go back to sign-in; anything else is returned as text to show in place. */
  const handleError = useCallback(
    (e: unknown): string => {
      if (e instanceof ApiError && e.status === 401) onSignOut("Your session expired. Please sign in again.");
      return (e as Error).message;
    },
    [onSignOut],
  );

  useEffect(() => {
    Promise.all([getProviders(session.token), getOverview(session.token)])
      .then(([p, o]) => {
        setProviders(p.providers);
        setProvider(p.default);
        setOverview(o);
      })
      .catch((e) => setError(handleError(e)));
  }, [session.token, handleError]);

  const quiet = "rounded-lg px-3 py-1.5 text-sm font-medium text-pine hover:bg-white";
  return (
    <div className="flex h-full flex-col">
      <header className="flex flex-wrap items-center gap-x-2 gap-y-1 border-b border-line px-4 py-2.5 sm:px-6">
        <img src="/logo.svg" alt="" className="size-6" />
        <span className="mr-auto text-xl font-bold">Expense Tracker</span>
        <label className="flex items-center gap-2 text-sm text-moss">
          <span className="max-sm:sr-only">Model</span>
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value as ProviderName)}
            className="rounded-lg border border-line bg-white px-2 py-1.5 text-ink max-sm:w-36"
          >
            {providers.map((p) => (
              <option key={p.name} value={p.name} disabled={!p.configured}>
                {LABELS[p.name]}: {p.configured ? p.model : "no API key"}
              </option>
            ))}
          </select>
        </label>
        <button className={quiet} onClick={() => setConnecting(true)}>Connect via MCP</button>
        <button className={quiet} onClick={() => onSignOut()}>Sign out</button>
      </header>
      {error && <p role="alert" className="px-6 py-2 text-sm text-alert">{error}</p>}
      <div className="flex min-h-0 flex-1">
        <Chat session={session} provider={provider} onError={handleError} />
        {overview && <OverviewPanel overview={overview} />}
      </div>
      {connecting && <ConnectDialog token={session.token} onClose={() => setConnecting(false)} onError={handleError} />}
    </div>
  );
}

const LABELS: Record<ProviderName, string> = { groq: "Groq", anthropic: "Anthropic", openai: "OpenAI" };
