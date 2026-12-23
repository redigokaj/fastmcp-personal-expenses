import { useEffect, useRef, useState } from "react";
import { createMcpToken, createTunnel, getTunnel } from "./api";

export default function ConnectDialog({ token, onClose, onError }: {
  token: string;
  onClose: () => void;
  onError: (e: unknown) => string;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [url, setUrl] = useState(`${location.origin}/mcp`);
  const [mcpToken, setMcpToken] = useState<{ token: string; expires_in_days: number } | null>(null);
  const [tunnelUrl, setTunnelUrl] = useState("");
  const [openingTunnel, setOpeningTunnel] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  // A tunnel outlives this dialog, so show the one that is already open.
  useEffect(() => {
    getTunnel(token)
      .then(({ url }) => url && showTunnel(url))
      .catch((e) => setError(onError(e)));
  }, [token, onError]);

  function showTunnel(publicUrl: string) {
    setTunnelUrl(publicUrl);
    setUrl(publicUrl);
  }

  async function openTunnel() {
    setError("");
    setOpeningTunnel(true);
    try {
      showTunnel((await createTunnel(token)).url);
    } catch (e) {
      setError(onError(e));
    } finally {
      setOpeningTunnel(false);
    }
  }

  async function create() {
    setError("");
    try {
      setMcpToken(await createMcpToken(token));
    } catch (e) {
      setError(onError(e));
    }
  }

  const bearer = mcpToken?.token ?? "";
  const cli = `claude mcp add --transport http expense-tracker ${url} --header "Authorization: Bearer ${bearer}"`;
  const json = JSON.stringify(
    { mcpServers: { "expense-tracker": { type: "http", url, headers: { Authorization: `Bearer ${bearer}` } } } },
    null,
    2,
  );

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="connect-title"
      className="m-auto max-h-[90dvh] w-[min(40rem,calc(100vw-2rem))] overflow-y-auto rounded-2xl bg-white p-6 text-ink backdrop:bg-pine-deep/50"
    >
      <h2 id="connect-title" className="text-2xl font-bold">Connect another AI to your expenses</h2>
      <p className="mt-2 text-moss">
        Any MCP client that accepts a bearer token can read your expenses. The token cannot change them.
      </p>
      <label className="mt-5 block text-sm font-medium">
        Server URL
        <input value={url} onChange={(e) => setUrl(e.target.value)} className="mt-1 w-full rounded-lg border border-moss/50 px-3 py-2 font-mono text-sm" />
      </label>
      {tunnelUrl ? (
        <>
          <Snippet title="Public link" text={tunnelUrl} />
          <p className="mt-1 text-sm text-moss">
            Works from any machine, with an access token, until the server stops.
          </p>
        </>
      ) : (
        <>
          <p className="mt-3 text-sm text-moss">
            To connect from other machines, create a public link. It exposes only the MCP server, not this site.
          </p>
          <button
            onClick={openTunnel}
            disabled={openingTunnel}
            className="mt-2 mr-2 rounded-lg border border-pine px-4 py-2 font-semibold text-pine hover:bg-mist disabled:opacity-60"
          >
            {openingTunnel ? "Creating tunnel…" : "Create Tunnel with Gradio"}
          </button>
        </>
      )}
      {error && <p role="alert" className="mt-3 text-sm text-alert">{error}</p>}
      {mcpToken ? (
        <>
          <Snippet title="Claude Code" text={cli} />
          <Snippet title="Clients with a JSON config" text={json} />
          <p className="mt-3 text-sm text-moss">
            Valid for {mcpToken.expires_in_days} days. Treat it like a password: anyone who has it can read your expenses.
          </p>
        </>
      ) : (
        <button onClick={create} className="mt-5 rounded-lg bg-pine px-4 py-2 font-semibold text-white hover:bg-pine-deep">
          Create access token
        </button>
      )}
      <button onClick={() => dialog.current?.close()} className="mt-5 ml-auto block rounded-lg px-4 py-2 font-medium text-pine hover:bg-mist">
        Close
      </button>
    </dialog>
  );
}

function Snippet({ title, text }: { title: string; text: string }) {
  const [label, setLabel] = useState("Copy");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setLabel("Copied");
    } catch {
      setLabel("Select the text to copy");
    }
  }
  return (
    <div className="mt-4">
      <div className="flex items-center justify-between text-sm">
        <h3 className="font-medium">{title}</h3>
        <button onClick={copy} className="rounded px-2 py-1 font-medium text-pine hover:bg-mist">{label}</button>
      </div>
      <pre className="mt-1 max-h-44 overflow-auto rounded-lg bg-mist p-3 text-xs break-all whitespace-pre-wrap">{text}</pre>
    </div>
  );
}
