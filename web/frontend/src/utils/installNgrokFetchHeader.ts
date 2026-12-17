type FetchFn = typeof globalThis.fetch;

const NGROK_SKIP_HEADER = "ngrok-skip-browser-warning";

function resolveUrl(input: RequestInfo | URL, baseOrigin: string): URL | null {
  try {
    if (typeof input === "string") return new URL(input, baseOrigin);
    if (input instanceof URL) return new URL(input.href, baseOrigin);
    return new URL(input.url, baseOrigin);
  } catch {
    return null;
  }
}

/**
 * 为同源 `/api/` 请求自动附加 `ngrok-skip-browser-warning` 请求头，
 * 避免 ngrok 免费版在浏览器 `User-Agent` 下返回 `ERR_NGROK_6024` HTML 警示页。
 */
export function installNgrokFetchHeader(
  baseFetch: FetchFn,
  baseOrigin: string,
): FetchFn {
  return (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const resolved = resolveUrl(input, baseOrigin);
    if (!resolved || resolved.origin !== baseOrigin || !resolved.pathname.startsWith("/api/")) {
      return baseFetch(input, init);
    }

    const headers = new Headers(
      init?.headers ?? (input instanceof Request ? input.headers : undefined),
    );
    if (!headers.has(NGROK_SKIP_HEADER)) {
      headers.set(NGROK_SKIP_HEADER, "1");
    }
    return baseFetch(input, { ...init, headers });
  };
}
