import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { brotliCompressSync } from 'node:zlib';
import { WebSocket } from 'ws';
import { createServer } from './server.mjs';

const root = mkdtempSync(path.join(os.tmpdir(), 'rally-'));
writeFileSync(path.join(root, 'a.js.br'), brotliCompressSync('hello'));
const server = createServer({ loadTimeout: 300, root });
await new Promise(r => server.listen(0, r));
const url = `ws://localhost:${server.address().port}/ws`;
const open = [];
test.after(() => { open.forEach(c => c.ws.terminate()); server.close(); server.closeAllConnections(); });

async function client() {
  const ws = new WebSocket(url), inbox = [], waiting = [];
  ws.on('message', d => { inbox.push(JSON.parse(d)); waiting.splice(0).forEach(f => f()); });
  await new Promise(r => ws.on('open', r));
  const c = {
    ws, inbox,
    send: m => ws.send(JSON.stringify(m)),
    async next(t, ok = () => true) {
      const end = Date.now() + 2000;
      for (;;) {
        const i = inbox.findIndex(m => m.t === t && ok(m));
        if (i >= 0) return inbox.splice(i, 1)[0];
        if (Date.now() > end) throw new Error(`no "${t}" message`);
        await new Promise(r => { waiting.push(r); setTimeout(r, 100); });
      }
    }
  };
  open.push(c);
  return c;
}

async function pair() {
  const a = await client(), b = await client();
  a.send({ t: 'create', name: 'Ana', car: 1, color: 2 });
  const { code } = await a.next('room');
  b.send({ t: 'join', code: code.toLowerCase(), name: '<b>Budi</b>', car: 99, color: -4 });
  await a.next('room', m => m.players.length === 2);
  return { a, b, code, room: await b.next('room') };
}

async function race() {
  const p = await pair();
  p.a.send({ t: 'start' });
  const s = await p.a.next('start');
  await p.b.next('start');
  p.a.send({ t: 'loaded' }); p.b.send({ t: 'loaded' });
  await p.a.next('go'); await p.b.next('go');
  return { ...p, grid: s.grid, seatOf: name => s.grid.findIndex(g => g.name.includes(name)) };
}

const state = seat => { const k = Array(14).fill(1.5); k[0] = seat; return { t: 's', k }; };
const quiet = async (c, t) => { await new Promise(r => setTimeout(r, 120)); assert.ok(!c.inbox.some(m => m.t === t), `unexpected "${t}"`); };

test('join cleans names and clamps choices', async () => {
  const { room } = await pair();
  const budi = room.players.find(p => p.id === room.you);
  assert.deepEqual([budi.name, budi.car, budi.color], ['bBudib', 9, 0]);
  assert.notEqual(room.host, room.you);
});

test('unknown code and running race refuse entry', async () => {
  const { code } = await race(), c = await client();
  c.send({ t: 'join', code: '????' });
  assert.match((await c.next('err')).message, /No room/);
  c.send({ t: 'join', code });
  assert.match((await c.next('err')).message, /mid-race/);
});

test('only the host changes the setup or starts', async () => {
  const { a, b } = await pair();
  b.send({ t: 'setup', track: 1, laps: 5, bots: false }); b.send({ t: 'start' });
  await quiet(a, 'start');
  a.send({ t: 'setup', track: 1, laps: 5, bots: false });
  const r = await b.next('room', m => m.laps === 5);
  assert.deepEqual([r.track, r.bots], [1, false]);
  a.send({ t: 'start' });
  assert.equal((await b.next('start')).grid.length, 2);
});

test('states reach others only for seats the sender owns', async () => {
  const { a, b, seatOf } = await race();
  b.send(state(seatOf('Budi')));
  assert.equal((await a.next('s')).k[0], seatOf('Budi'));
  b.send(state(seatOf('Ana'))); b.send(state(0));        // 0 is a bot: host only
  await quiet(a, 's');
  a.send(state(0));
  assert.equal((await b.next('s')).k[0], 0);
});

test('a leaver becomes a bot and the host role moves on', async () => {
  const { a, b, seatOf } = await race();
  a.ws.close();
  const left = await b.next('left');
  assert.equal(left.seat, seatOf('Ana'));
  const room = await b.next('room', m => m.players.length === 1);
  assert.equal(room.host, room.you);
  const c = await client();
  b.send(state(left.seat)); b.send({ t: 'lobby' });
  assert.equal((await b.next('room', m => !m.racing)).racing, false);
  c.send({ t: 'join', code: room.code });
  assert.equal((await c.next('room')).players.length, 2);
});

test('a player who never loads does not block the start', async () => {
  const { a, b } = await pair();
  a.send({ t: 'start' });
  await a.next('start');
  a.send({ t: 'loaded' });
  await a.next('go'); await b.next('go');
});

test('events relay with a fixed shape and bad input is ignored', async () => {
  const { a, b, seatOf } = await race();
  b.ws.send('not json'); b.send({ t: 'constructor' }); b.send({ t: 'e', kind: 'hack', seat: seatOf('Budi') });
  b.send({ t: 'e', kind: 'use', seat: seatOf('Budi'), item: 2, target: 1, d: 12.5, extra: 'x' });
  assert.deepEqual(await a.next('e'), { t: 'e', kind: 'use', seat: seatOf('Budi'), item: 2, target: 1, d: 12.5, lat: 0, time: 0 });
});

test('files stay inside the build folder', async () => {
  const r = await fetch(`http://localhost:${server.address().port}/..%2f..%2fserver%2fpackage.json`);
  assert.equal(r.status, 404);
});

test('Brotli files are unpacked for browsers that cannot take them', async () => {
  const get = encoding => new Promise(done => http.get({ port: server.address().port, path: '/a.js.br', headers: { 'Accept-Encoding': encoding } }, res => {
    const parts = [];
    res.on('data', d => parts.push(d)).on('end', () => done([res.headers['content-encoding'], Buffer.concat(parts)]));
  }));
  assert.deepEqual(await get('gzip'), [undefined, Buffer.from('hello')]);
  assert.deepEqual(await get('gzip, br'), ['br', brotliCompressSync('hello')]);
});

test('a phone pairs with a screen by code and drives it', async () => {
  const screen = await client(), phone = await client();
  screen.send({ t: 'screen' });
  const { code, address } = await screen.next('code');
  assert.match(code, /^\d{4}$/);
  assert.match(address, new RegExp(`:${server.address().port}$`));
  phone.send({ t: 'pad', x: 1, b: 1 });                     // ignored before pairing
  phone.send({ t: 'pair', code });
  await phone.next('paired');
  assert.equal((await screen.next('phone')).on, true);
  phone.send({ t: 'pad', x: -7, b: 99 });
  assert.deepEqual(await screen.next('pad'), { t: 'pad', x: -1, b: 15 });
  phone.send({ t: 'pick', i: 2, n: 5 });
  assert.deepEqual(await screen.next('pick'), { t: 'pick', i: 2, n: 5 });
  screen.send({ t: 'ui', n: 5, drive: true });
  assert.equal((await phone.next('ui')).drive, true);
  phone.ws.close();
  assert.equal((await screen.next('phone')).on, false);
});

test('a new phone takes over, and a returning screen keeps its code', async () => {
  const screen = await client(), first = await client(), second = await client();
  screen.send({ t: 'screen' });
  const { code } = await screen.next('code');
  first.send({ t: 'pair', code }); await first.next('paired');
  second.send({ t: 'pair', code }); await second.next('paired');
  await first.next('taken');
  first.ws.close();
  await quiet(second, 'gone');
  screen.ws.close();
  await second.next('gone');
  const back = await client();
  back.send({ t: 'screen', code });
  assert.equal((await back.next('code')).code, code);
});

test('guessing codes runs out of tries', async () => {
  const phone = await client();
  for (let i = 0; i < 11; i++) phone.send({ t: 'pair', code: 'nope' });
  await phone.next('err', m => m.message.startsWith('Too many'));
});
