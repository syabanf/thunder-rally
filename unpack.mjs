// GitHub Pages sends packed files without the header that tells a browser to unpack them, so the page does it.
// publish.mjs repacks Build/ as gzip, which unpacks while it downloads. Tracks stay Brotli to fit the 1 GB limit.
const types = { js: "text/javascript", wasm: "application/wasm" };
const download = window.fetch.bind(window);
const get = async url => {
  const response = await download(url);
  if (!response.ok) throw new Error(`${response.status} for ${url}`);
  return response;
};
const sizes = get("Build/sizes.json").then(r => r.json());

async function unpackBuild(url) {
  const name = url.split("/").pop().slice(0, -3);
  const headers = { "Content-Type": types[name.split(".").pop()] ?? "application/octet-stream", "Content-Length": (await sizes)[name] };
  return new Response((await get(url.replace(/br$/, "gz"))).body.pipeThrough(new DecompressionStream("gzip")), { headers });
}

const unpackTrack = url => new Promise((done, fail) => {
  const worker = new Worker("unpack-track.js");
  worker.onmessage = e => { worker.terminate(); done(new Response(e.data)); };
  worker.onerror = e => { worker.terminate(); fail(new TypeError(e.message)); };
  worker.postMessage(url.replace(/br$/, "brotli"));
});

window.fetch = (input, init) => {
  const url = new URL(input.url ?? input, location.href).href;
  if (!url.endsWith(".br")) return download(input, init);
  return url.includes("/Build/") ? unpackBuild(url) : unpackTrack(url);
};

/// Unity loads its framework through a script tag, which passes fetch by.
export const script = async url => URL.createObjectURL(await (await unpackBuild(url)).blob());
