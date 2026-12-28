// Pairs a phone with the game screen without the race server. The two talk directly over WebRTC,
// and the public PeerJS broker introduces them. The game and controller.html open a WebSocket to /ws
// as they do on server.mjs, get this link in its place, and exchange the same messages.
(() => {
  const ID = "thunder-rally-", TIMEOUT = 15000, RETRY = 4000;
  const address = location.host + location.pathname.replace(/\/[^/]*$/, "");
  const freshCode = () => String(crypto.getRandomValues(new Uint32Array(1))[0] % 10000).padStart(4, "0");
  let peer;
  addEventListener("pagehide", () => peer?.destroy());        // tells the other side at once

  class Link {
    readyState = 0;

    constructor() { setTimeout(() => { this.readyState = 1; this.onopen?.(); }); }

    send(text) {
      const m = JSON.parse(text);
      if (m.t === "screen") this.host(m.code || freshCode());
      else if (m.t === "pair") this.pair(m.code);
      else if (["ui", "pad", "pick"].includes(m.t)) { if (this.other?.open) this.other.send(m); }
      else this.close();                                      // online rooms need server.mjs
    }

    close() { this.readyState = 3; this.onclose?.(); }

    tell(m) { this.onmessage?.({ data: JSON.stringify(m) }); }

    /// The game screen: waits under its code. The latest phone to pair takes over.
    host(code) {
      const mine = peer = new Peer(ID + code);
      let known = false;
      mine.on("open", () => { known = true; this.tell({ t: "code", code, address }); });
      mine.on("disconnected", () => setTimeout(() => { if (!mine.destroyed) mine.reconnect(); }, RETRY));
      mine.on("error", e => {
        if (known) return;
        mine.destroy();
        if (e.type === "unavailable-id") this.host(freshCode());
        else setTimeout(() => this.host(code), RETRY);
      });
      mine.on("connection", phone => {
        phone.on("open", () => {
          const before = this.other;
          this.other = phone;
          if (before?.open) { before.send({ t: "taken" }); setTimeout(() => before.close(), 500); }
          phone.send({ t: "paired" });
          this.tell({ t: "phone", on: true });
        });
        phone.on("data", m => {
          if (phone !== this.other) return;
          if (m?.t === "pad") this.tell({ t: "pad", x: Math.max(-1, Math.min(1, Number(m.x) || 0)), b: m.b & 15 });
          else if (m?.t === "pick") this.tell({ t: "pick", i: m.i >>> 0, n: m.n >>> 0 });
        });
        phone.on("close", () => {
          if (phone !== this.other) return;
          this.other = null;
          this.tell({ t: "phone", on: false });
        });
      });
    }

    /// The phone: calls the screen that shows the code.
    pair(code) {
      peer?.destroy();
      const mine = peer = new Peer();
      let done = false;
      const fail = message => { if (done || mine !== peer) return; done = true; mine.destroy(); this.tell({ t: "err", message }); };
      setTimeout(fail, TIMEOUT, "Could not reach the game. Put the phone and the screen on the same Wi-Fi.");
      mine.on("error", e => fail(e.type === "peer-unavailable" ? "No screen shows that code." : "Could not reach the pairing service."));
      mine.on("open", () => {
        const screen = this.other = mine.connect(ID + code, { serialization: "json" });
        screen.on("data", m => {
          if (m?.t === "paired") done = true;
          if (["paired", "taken", "ui"].includes(m?.t)) this.tell(m);
          if (m?.t === "taken") this.other = null;
        });
        screen.on("close", () => { if (done && screen === this.other) this.tell({ t: "gone" }); });
      });
    }
  }

  window.WebSocket = new Proxy(WebSocket, {
    construct: (Socket, args) => new URL(args[0]).host === location.host ? new Link() : new Socket(...args)
  });
})();
