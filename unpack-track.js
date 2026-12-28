// Downloads and unpacks one track off the main thread.
importScripts("brotli.js");
onmessage = async e => {
  try {
    const response = await fetch(e.data);
    if (!response.ok) throw new Error(`${response.status} for ${e.data}`);
    const data = require("decompress.js")(new Uint8Array(await response.arrayBuffer()));
    postMessage(data, [data.buffer]);
  } catch (error) {
    setTimeout(() => { throw error; });       // reaches the page as worker.onerror
  }
};
