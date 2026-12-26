// The access token lives in memory only. The refresh token is an HTTP-only
// cookie that this code cannot read, and is used to get a new access token.
let accessToken = null;
let refreshing = null;
let onSessionEnd = () => {};

export class ApiError extends Error {
  constructor(message, status, fields = {}) {
    super(message);
    this.status = status;
    this.fields = fields;
  }
}

export function setAccessToken(token) {
  accessToken = token;
}

export function setSessionEndHandler(handler) {
  onSessionEnd = handler;
}

async function send(method, path, body) {
  try {
    return await fetch(`/api${path}`, {
      method,
      headers: {
        ...(body !== undefined && { "Content-Type": "application/json" }),
        ...(accessToken && { Authorization: `Bearer ${accessToken}` }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Could not reach the server. Check your connection and try again.", 0);
  }
}

async function toError(response) {
  const detail = (await response.json().catch(() => ({}))).detail;
  if (Array.isArray(detail)) {
    // FastAPI's own validation errors: [{loc: ["body", "field"], msg}]
    const fields = Object.fromEntries(detail.map((d) => [d.loc.at(-1), d.msg.replace(/^Value error, /, "")]));
    return new ApiError("Some fields need attention.", response.status, fields);
  }
  if (detail?.fields) return new ApiError(detail.message, response.status, detail.fields);
  return new ApiError(detail || "Something went wrong on the server. Try again.", response.status);
}

/** Get a new access token from the cookie. Parallel callers share one request. */
export function refreshSession() {
  refreshing ??= (async () => {
    const response = await send("POST", "/auth/refresh");
    if (!response.ok) throw await toError(response);
    const session = await response.json();
    accessToken = session.access_token;
    return session.user;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export async function api(method, path, body, { raw = false } = {}) {
  let response = await send(method, path, body);
  if (response.status === 401 && accessToken) {
    try {
      await refreshSession();
    } catch (error) {
      if (error.status === 401) onSessionEnd();
      throw error;
    }
    response = await send(method, path, body);
  }
  if (!response.ok) throw await toError(response);
  if (raw) return response;
  return response.status === 204 ? null : response.json();
}

export const get = (path) => api("GET", path);
export const post = (path, body = {}) => api("POST", path, body);
export const put = (path, body) => api("PUT", path, body);
export const del = (path) => api("DELETE", path);
