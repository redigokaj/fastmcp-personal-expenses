import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { sendChat, type ProviderName, type Role, type Session, type ToolCall } from "./api";
import Hazel from "./Hazel";

interface Message {
  role: Role;
  content: string;
  toolCalls?: ToolCall[];
  model?: string;
}

const SUGGESTIONS = [
  "How much did I spend last month, by category?",
  "What did my laptop and phone cost?",
  "How much goes on the kids' school each month?",
  "Which utility bill varies the most?",
];
const HISTORY_LIMIT = 30;

export default function Chat({ session, provider, onError }: {
  session: Session;
  provider: ProviderName;
  onError: (e: unknown) => string;
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages, busy, error]);

  async function ask(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    const previous = messages;
    const next: Message[] = [...previous, { role: "user", content: question }];
    setMessages(next);
    setDraft("");
    setError("");
    setBusy(true);
    try {
      // An odd-length window always starts on a user turn, which every provider accepts.
      const history = next.slice(-(HISTORY_LIMIT - 1)).map(({ role, content }) => ({ role, content }));
      const answer = await sendChat(session.token, provider, history);
      setMessages([...next, { role: "assistant", content: answer.reply, toolCalls: answer.tool_calls, model: answer.model }]);
    } catch (e) {
      // Put the question back in the box so it can be retried.
      setMessages(previous);
      setDraft(question);
      setError(onError(e));
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void ask(draft);
  }
  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void ask(draft);
    }
  }

  return (
    <main className="flex min-w-0 flex-1 flex-col">
      <div className="flex-1 overflow-y-auto px-4 sm:px-6">
        <div className="mx-auto max-w-2xl space-y-6 py-8" aria-live="polite">
          {messages.length === 0 && !busy && (
            <section>
              <Hazel className="w-32" />
              <h1 className="mt-5 text-3xl font-bold text-balance">
                Hello {session.full_name.split(" ")[0]}. What would you like to know?
              </h1>
              <ul className="mt-6 divide-y divide-line border-y border-line">
                {SUGGESTIONS.map((s) => (
                  <li key={s}>
                    <button onClick={() => void ask(s)} className="w-full px-1 py-3 text-left text-pine hover:bg-white">
                      {s}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {messages.map((m, i) =>
            m.role === "user" ? (
              <p key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-pine px-4 py-2.5 wrap-anywhere whitespace-pre-wrap text-white">
                {m.content}
              </p>
            ) : (
              <Reply key={i} message={m} />
            ),
          )}
          {busy && (
            <div className="flex items-center gap-3">
              <Hazel busy className="size-11 shrink-0" />
              <p className="text-moss">Checking the receipts…</p>
            </div>
          )}
          {error && <p role="alert" className="text-alert">{error}</p>}
          <div ref={end} />
        </div>
      </div>
      <form onSubmit={onSubmit} className="px-4 pb-5 sm:px-6">
        <div className="mx-auto flex max-w-2xl items-end gap-2 rounded-2xl border border-moss/50 bg-white p-2 focus-within:border-pine focus-within:ring-1 focus-within:ring-pine">
          <textarea
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
            rows={1}
            maxLength={2000}
            aria-label="Ask Hazel about your expenses"
            placeholder="Ask Hazel about your expenses"
            className="field-sizing-content max-h-40 min-w-0 flex-1 resize-none bg-transparent px-2 py-2 outline-none placeholder:text-moss"
          />
          <button disabled={busy || !draft.trim()} className="rounded-xl bg-pine px-4 py-2 font-semibold text-white hover:bg-pine-deep disabled:opacity-40">
            Ask
          </button>
        </div>
      </form>
    </main>
  );
}

function Reply({ message }: { message: Message }) {
  const calls = message.toolCalls ?? [];
  return (
    <article className="flex gap-3">
      <Hazel className="size-11 shrink-0" />
      <div className="min-w-0 flex-1 pt-1.5">
        <div className="reply">
          {/* Images are dropped: a remote image URL could leak data from the conversation. */}
          <Markdown remarkPlugins={[remarkGfm]} disallowedElements={["img"]}>{message.content}</Markdown>
        </div>
        {calls.length > 0 && (
          <details className="mt-3 text-sm text-moss">
            <summary className="w-fit cursor-pointer">
              {calls.length === 1 ? "1 lookup" : `${calls.length} lookups`} with {message.model}
            </summary>
            <ul className="mt-2 space-y-1 font-mono text-xs">
              {calls.map((c, i) => (
                <li key={i} className={`wrap-anywhere ${c.is_error ? "text-alert" : ""}`}>
                  {c.name}({Object.entries(c.arguments).filter(([, v]) => v !== null).map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(", ")})
                  {c.is_error && " failed"}
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
    </article>
  );
}
