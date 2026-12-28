// Serves the web build, relays online races and pairs phones with a screen as its controller. Usage: PORT=8123 node server.mjs
import http from 'node:http';
import { createReadStream, promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createBrotliDecompress } from 'node:zlib';
import { randomInt } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { WebSocketServer } from 'ws';

const SEATS = 8, CARS = 10, COLORS = 6, TRACKS = 12, STRIDE = 14;
const BOTS = ['Biscuit', 'Havoc', 'Pepper', 'Moss', 'Ziggy', 'Tango', 'Clover'];
const LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ', DIGITS = '0123456789', PAIR_TRIES = 10;
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../ThunderRally/Builds/Web');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.wasm': 'application/wasm', '.data': 'application/octet-stream', '.json': 'application/json' };

const int = (v, max) => Math.min(max - 1, Math.max(0, Math.trunc(Number(v)) || 0));
const freshCode = (from, taken) => {
  let code;
  do code = Array.from({ length: 4 }, () => from[randomInt(from.length)]).join(''); while (taken.has(code));
  return code;
};

/// What a phone has to type to reach this server. A phone cannot open the computer's "localhost".
function addressFor(host = '') {
  if (!/^(localhost|127\.0\.0\.1|\[::1\])(:|$)/.test(host)) return host;
  const lan = Object.values(os.networkInterfaces()).flat().find(a => a.family === 'IPv4' && /^(192\.168|10|172\.(1[6-9]|2\d|3[01]))\./.test(a.address));
  return lan ? host.replace(/^(\[::1\]|[^:]+)/, lan.address) : host;
}
const num = v => (Number.isFinite(v) ? v : 0);

async function serveFile(root, req, res) {
  try {
    const url = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const file = path.join(root, url === '/' ? 'index.html' : url);
    if (!file.startsWith(root + path.sep)) throw new Error('outside root');
    const { size } = await fs.stat(file);
    const brotli = file.endsWith('.br');
    const headers = { 'Content-Type': TYPES[path.extname(brotli ? file.slice(0, -3) : file)] ?? 'application/octet-stream', 'Cache-Control': 'no-cache' };
    // Browsers accept Brotli over HTTPS or localhost only, so plain HTTP on a LAN gets the file unpacked here.
    const unpack = brotli && !/\bbr\b/.test(req.headers['accept-encoding'] ?? '');
    if (!unpack) headers['Content-Length'] = size;
    if (brotli && !unpack) headers['Content-Encoding'] = 'br';
    res.writeHead(200, headers);
    if (req.method === 'HEAD') res.end();
    else if (unpack) createReadStream(file).pipe(createBrotliDecompress()).pipe(res);
    else createReadStream(file).pipe(res);
  } catch {
    res.writeHead(404).end('Not found');
  }
}

export function createServer({ loadTimeout = 60000, root = ROOT } = {}) {
  const rooms = new Map(), screens = new Map();
  let nextId = 1;
  const server = http.createServer((req, res) => serveFile(root, req, res));
  const wss = new WebSocketServer({ server, path: '/ws', maxPayload: 8192 });

  const send = (c, m) => { if (c.ws.readyState === 1 && c.ws.bufferedAmount < 262144) c.ws.send(JSON.stringify(m)); };
  const cast = (room, m, except) => room.players.forEach(p => p !== except && send(p, m));
  const look = p => ({ id: p.id, name: p.name, car: p.car, color: p.color });
  const publish = room => room.players.forEach(p => send(p, {
    t: 'room', code: room.code, you: p.id, host: room.players[0].id, track: room.track, laps: room.laps, bots: room.bots,
    racing: room.state !== 'lobby', players: room.players.map(look)
  }));

  function dress(p, m) {
    p.name = String(m.name ?? '').replace(/[^\p{L}\p{N} _.-]/gu, '').trim().slice(0, 14) || 'Racer';
    p.car = int(m.car, CARS);
    p.color = int(m.color, COLORS);
  }

  function enter(p, room) {
    leave(p);
    p.room = room;
    room.players.push(p);
    publish(room);
  }

  function leave(p) {
    const room = p.room;
    if (!room) return;
    p.room = null;
    room.players = room.players.filter(x => x !== p);
    if (!room.players.length) { clearTimeout(room.timer); rooms.delete(room.code); return; }
    const seat = room.grid.findIndex(g => g.id === p.id);
    if (seat >= 0) room.grid[seat].id = 0;                 // the host drives an abandoned kart
    if (room.state !== 'lobby') cast(room, { t: 'left', seat, host: room.players[0].id });
    publish(room);
    if (room.state === 'loading') checkLoaded(room);
  }

  function start(room) {
    const humans = room.players.map(look).sort(() => randomInt(2) - .5);
    const bots = room.bots ? BOTS.slice(0, SEATS - humans.length).map(name => ({ id: 0, name, car: randomInt(CARS), color: randomInt(COLORS) })) : [];
    room.grid = [...bots, ...humans];
    room.state = 'loading';
    room.players.forEach(p => { p.loaded = false; });
    cast(room, { t: 'start', track: room.track, laps: room.laps, host: room.players[0].id, grid: room.grid });
    room.timer = setTimeout(() => go(room), loadTimeout);
  }

  const checkLoaded = room => { if (room.players.every(p => p.loaded)) go(room); };
  function go(room) {
    if (room.state !== 'loading') return;
    clearTimeout(room.timer);
    room.state = 'racing';
    cast(room, { t: 'go' });
  }

  const owns = (p, seat) => {
    const g = p.room.grid[seat];
    return g && (g.id === p.id || (g.id === 0 && p.room.players[0] === p));
  };

  /// Ends a pairing from either side. The other side hears about it.
  function unpair(p) {
    if (p.phone) send(p.phone, { t: 'gone' });
    if (p.screen) send(p.screen, { t: 'phone', on: false });
    for (const other of [p.phone, p.screen]) if (other) other.phone = other.screen = null;
    p.phone = p.screen = null;
  }

  const handlers = {
    screen(p, m) {
      if (p.code) return;
      p.code = /^\d{4}$/.test(m.code) && !screens.has(m.code) ? m.code : freshCode(DIGITS, screens);      // a screen that reconnects keeps its code
      screens.set(p.code, p);
      send(p, { t: 'code', code: p.code, address: p.address });
    },
    pair(p, m) {
      const screen = p.tries-- > 0 ? screens.get(String(m.code)) : null;
      if (!screen || screen === p) return send(p, { t: 'err', message: p.tries < 0 ? 'Too many tries. Wait a few seconds.' : 'No screen shows that code.' });
      unpair(p);
      if (screen.phone) { send(screen.phone, { t: 'taken' }); screen.phone.screen = null; }
      screen.phone = p;
      p.screen = screen;
      send(p, { t: 'paired' });
      send(screen, { t: 'phone', on: true });
    },
    pad(p, m) { if (p.screen) send(p.screen, { t: 'pad', x: Math.max(-1, Math.min(1, num(m.x))), b: int(m.b, 16) }); },
    pick(p, m) { if (p.screen) send(p.screen, { t: 'pick', i: int(m.i, 1000), n: num(m.n) }); },
    ui(p, m) { if (p.phone) send(p.phone, m); },
    create(p, m) {
      const code = freshCode(LETTERS, rooms);
      dress(p, m);
      const room = { code, players: [], grid: [], state: 'lobby', track: 0, laps: 3, bots: true };
      rooms.set(code, room);
      enter(p, room);
    },
    join(p, m) {
      const room = rooms.get(String(m.code ?? '').toUpperCase());
      const problem = !room ? 'No room has that code.' : room.state !== 'lobby' ? 'That room is mid-race. Try again when it ends.' : room.players.length >= SEATS ? 'That room is full.' : null;
      if (problem) return send(p, { t: 'err', message: problem });
      dress(p, m);
      enter(p, room);
    },
    leave,
    look(p, m) { if (p.room?.state === 'lobby') { dress(p, m); publish(p.room); } },
    setup(p, m) {
      const room = p.room;
      if (room?.state !== 'lobby' || room.players[0] !== p) return;
      Object.assign(room, { track: int(m.track, TRACKS), laps: Math.max(1, int(m.laps, 6)), bots: !!m.bots });
      publish(room);
    },
    start(p) { if (p.room?.state === 'lobby' && p.room.players[0] === p) start(p.room); },
    loaded(p) { if (p.room?.state === 'loading') { p.loaded = true; checkLoaded(p.room); } },
    lobby(p) {
      const room = p.room;
      if (!room || room.state === 'lobby' || room.players[0] !== p) return;
      clearTimeout(room.timer);
      room.state = 'lobby';
      room.grid = [];
      publish(room);
    },
    s(p, m) {
      if (p.room?.state !== 'racing' || !Array.isArray(m.k) || m.k.length % STRIDE || m.k.length > SEATS * STRIDE) return;
      const k = m.k.map(num);
      for (let i = 0; i < k.length; i += STRIDE) if (!owns(p, k[i])) return;
      cast(p.room, { t: 's', k }, p);
    },
    e(p, m) {
      if (p.room?.state !== 'racing' || !owns(p, m.seat) || !['use', 'spin', 'fin'].includes(m.kind)) return;
      cast(p.room, { t: 'e', kind: m.kind, seat: m.seat, item: num(m.item), target: num(m.target), d: num(m.d), lat: num(m.lat), time: num(m.time) }, p);
    }
  };

  wss.on('connection', (ws, req) => {
    const p = { ws, id: nextId++, room: null, name: 'Racer', car: 0, color: 0, loaded: false, alive: true, budget: 200,
      address: addressFor(req.headers.host), code: null, phone: null, screen: null, tries: PAIR_TRIES };
    clients.add(p);
    ws.on('pong', () => { p.alive = true; });
    ws.on('error', () => ws.terminate());
    ws.on('close', () => { clients.delete(p); leave(p); unpair(p); screens.delete(p.code); });
    ws.on('message', data => {
      if (p.budget-- <= 0) return;
      let m;
      try { m = JSON.parse(data); } catch { return; }
      if (m && Object.hasOwn(handlers, m.t)) handlers[m.t](p, m);
    });
  });

  const clients = new Set();
  const refill = setInterval(() => clients.forEach(p => { p.budget = 200; }), 1000);
  const beat = setInterval(() => clients.forEach(p => {
    if (!p.alive) return p.ws.terminate();
    p.alive = false;
    p.tries = PAIR_TRIES;
    p.ws.ping();
  }), 15000);
  server.on('close', () => { clearInterval(refill); clearInterval(beat); });
  return server;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT) || 8123;
  createServer().listen(port, () => console.log(`Thunder Rally: http://localhost:${port}`));
}
