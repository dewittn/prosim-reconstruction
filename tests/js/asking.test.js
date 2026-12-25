import { afterAll, expect, test } from "bun:test";
import { ask } from "../../web/static/js/asking.js";

const server = Bun.serve({
  port: 0,
  fetch({ url, headers }) {
    if (url.endsWith("/never")) return new Promise(() => {});
    if (url.endsWith("/moved")) return Response.redirect("/who", 303);
    const who = headers.get("X-From-Script") ?? "a person";
    return new Response(url.endsWith("/who") ? who : "Hello");
  },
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

test("a request says it comes from a script, also after a redirect", async () => {
  const save = { method: "POST", body: new URLSearchParams({ do: "save" }) };
  for (const [path, options] of [
    ["/who", {}],
    ["/moved", save],
  ]) {
    const { address, text } = await ask(at(path), 1000, options);
    expect([address, text]).toEqual([at("/who"), "1"]);
  }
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

test("nothing is asked once the asking is called off", async () => {
  const control = new AbortController();
  control.abort();
  const usual = globalThis.fetch;
  globalThis.fetch = async (_, { signal }) => {
    signal.throwIfAborted();
    return new Response("Too late");
  };
  try {
    const asking = ask("/", 1000, { signal: control.signal });
    await expect(asking).rejects.toThrow();
  } finally {
    globalThis.fetch = usual;
  }
});
