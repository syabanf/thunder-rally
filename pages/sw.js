// GitHub Pages sends packed files without the header that tells a browser to unpack them, so this worker does it.
// publish.mjs repacks Build/ as gzip, which unpacks while it downloads. Tracks stay Brotli to fit the 1 GB limit.
importScripts("brotli.js");
const unpackBrotli = require("decompress.js");
const types = { js: "application/javascript", wasm: "application/wasm" };

addEventListener("install", () => skipWaiting());
addEventListener("message", e => e.waitUntil(clients.claim()));
addEventListener("fetch", e => {
  if (new URL(e.request.url).pathname.endsWith(".br")) e.respondWith(unpack(e.request.url));
});

async function unpack(url) {
  const [folder, file] = url.split("/").slice(-2), name = file.slice(0, -3);
  const headers = { "Content-Type": types[name.split(".").pop()] ?? "application/octet-stream" };
  if (folder !== "Build") {
    const packed = await fetch(url);
    return packed.ok ? new Response(unpackBrotli(new Uint8Array(await packed.arrayBuffer())), { headers }) : packed;
  }
  const [packed, sizes] = await Promise.all([fetch(url.replace(/br$/, "gz")), fetch(new URL("sizes.json", url)).then(r => r.json())]);
  headers["Content-Length"] = sizes[name];
  return packed.ok ? new Response(packed.body.pipeThrough(new DecompressionStream("gzip")), { headers }) : packed;
}
