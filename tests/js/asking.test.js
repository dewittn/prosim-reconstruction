import { afterAll, expect, test } from "bun:test";
import { ask } from "../../web/static/js/asking.js";

const server = Bun.serve({
  port: 0,
  fetch: ({ url }) =>
    url.endsWith("/never") ? new Promise(() => {}) : new Response("Hello"),
});
const at = (path) => new URL(path, server.url).href;
afterAll(() => server.stop(true));

test("an answer comes back with its address and status", async () => {
  expect(await ask(at("/"), 1000)).toEqual({
    address: at("/"),
    status: 200,
    text: "Hello",
  });
});

test("a request that is never answered is given up", async () => {
  await expect(ask(at("/never"), 20)).rejects.toThrow();
});

test("a request can be stopped before its time", async () => {
  const control = new AbortController();
  const asked = ask(at("/never"), 60000, { signal: control.signal });
  control.abort();
  await expect(asked).rejects.toThrow();
});
