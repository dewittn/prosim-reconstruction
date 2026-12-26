const headers = () => {
  const spoken = globalThis.document?.documentElement.lang;
  return {
    "X-From-Script": "1",
    ...(spoken && { "X-Page-Language": spoken }),
  };
};

export async function ask(address, limit, { signal, ...options } = {}) {
  const control = new AbortController();
  const stop = () => control.abort();
  const timer = setTimeout(stop, limit);
  signal?.addEventListener("abort", stop);
  if (signal?.aborted) stop();
  try {
    const answer = await fetch(address, {
      cache: "no-store",
      ...options,
      headers: headers(),
      signal: control.signal,
    });
    const text = await answer.text();
    return { address: answer.url, status: answer.status, text };
  } finally {
    clearTimeout(timer);
  }
}

export const pageFrom = (text) =>
  new DOMParser().parseFromString(text, "text/html");
