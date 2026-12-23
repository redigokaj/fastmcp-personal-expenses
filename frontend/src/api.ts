export type Role = "user" | "assistant";
export type ProviderName = "groq" | "anthropic" | "openai";

export interface ToolCall {
  name: string;
  arguments: Record<string, unknown>;
  is_error: boolean;
}
export interface ChatReply {
  reply: string;
  provider: ProviderName;
  model: string;
  tool_calls: ToolCall[];
}
export interface Provider {
  name: ProviderName;
  model: string;
  configured: boolean;
}
export interface Overview {
  first_date: string;
  last_date: string;
  expense_count: number;
  currency: string;
  total: number;
  groups: { group: string; count: number; total: number }[];
}
export interface Session {
  token: string;
  full_name: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, token: string | null, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: {
        ...(body !== undefined && { "Content-Type": "application/json" }),
        ...(token && { Authorization: `Bearer ${token}` }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Can't reach the server. Check that it is running.", 0);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`;
    throw new ApiError(detail, response.status);
  }
  return data as T;
}

export const login = (username: string, password: string) =>
  request<Session>("/auth/login", null, { username, password });

export const getProviders = (token: string) =>
  request<{ default: ProviderName; providers: Provider[] }>("/providers", token);

export const getOverview = (token: string) => request<Overview>("/overview", token);

export const createMcpToken = (token: string) =>
  request<{ token: string; expires_in_days: number }>("/auth/mcp-token", token, {});

export const getTunnel = (token: string) => request<{ url: string | null }>("/tunnel", token);

export const createTunnel = (token: string) => request<{ url: string }>("/tunnel", token, {});

export const sendChat = (
  token: string,
  provider: ProviderName,
  messages: { role: Role; content: string }[],
) => request<ChatReply>("/chat", token, { provider, messages });
