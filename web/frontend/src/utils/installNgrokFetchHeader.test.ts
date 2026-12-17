import { describe, expect, it, vi } from "vitest";
import { installNgrokFetchHeader } from "./installNgrokFetchHeader";

describe("installNgrokFetchHeader", () => {
  it("adds ngrok-skip-browser-warning header for relative /api/ requests", async () => {
    const inner = vi.fn().mockResolvedValue(new Response("{}"));
    const wrapped = installNgrokFetchHeader(inner, "https://dove-magnitude-runner.ngrok-free.dev");

    await wrapped("/api/arknights/operators");

    expect(inner).toHaveBeenCalledTimes(1);
    const [, init] = inner.mock.calls[0];
    const headers = new Headers(init?.headers);
    expect(headers.get("ngrok-skip-browser-warning")).toBe("1");
  });

  it("preserves existing headers on POST /api/ requests", async () => {
    const inner = vi.fn().mockResolvedValue(new Response("{}"));
    const wrapped = installNgrokFetchHeader(inner, "https://dove-magnitude-runner.ngrok-free.dev");

    await wrapped("https://dove-magnitude-runner.ngrok-free.dev/api/compute/evaluate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });

    const [, init] = inner.mock.calls[0];
    const headers = new Headers(init?.headers);
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(headers.get("ngrok-skip-browser-warning")).toBe("1");
  });

  it("does not add the header to cross-origin or non-api URLs", async () => {
    const inner = vi.fn().mockResolvedValue(new Response("ok"));
    const wrapped = installNgrokFetchHeader(inner, "https://dove-magnitude-runner.ngrok-free.dev");

    await wrapped("https://example.com/api/data");
    await wrapped("/assets/index.js");

    expect(new Headers(inner.mock.calls[0][1]?.headers).has("ngrok-skip-browser-warning")).toBe(false);
    expect(new Headers(inner.mock.calls[1][1]?.headers).has("ngrok-skip-browser-warning")).toBe(false);
  });

  it("keeps caller-specified ngrok-skip-browser-warning value", async () => {
    const inner = vi.fn().mockResolvedValue(new Response("{}"));
    const wrapped = installNgrokFetchHeader(inner, "https://dove-magnitude-runner.ngrok-free.dev");

    await wrapped("/api/health", {
      headers: new Headers({ "ngrok-skip-browser-warning": "custom" }),
    });

    const headers = new Headers(inner.mock.calls[0][1]?.headers);
    expect(headers.get("ngrok-skip-browser-warning")).toBe("custom");
  });
});
