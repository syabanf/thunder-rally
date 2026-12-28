// Publishes ThunderRally/Builds/Web to GitHub Pages: node pages/publish.mjs
// Sends the site in parts, because GitHub refuses large pushes, then points gh-pages at the result.
import { execFileSync } from 'node:child_process';
import { cpSync, copyFileSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brotliDecompressSync, gzipSync } from 'node:zlib';

const here = dirname(fileURLToPath(import.meta.url)), builds = join(here, '../ThunderRally/Builds'), site = join(builds, 'Pages');
const PART = 95e6;
const git = (...args) => execFileSync('git', args, { cwd: site, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] }).trim();

rmSync(site, { recursive: true, force: true });
cpSync(join(builds, 'Web'), site, { recursive: true });
rmSync(join(site, 'controller.html'));          // pairing a phone needs the game server
for (const file of ['sw.js', 'brotli.js']) copyFileSync(join(here, file), join(site, file));
writeFileSync(join(site, '.nojekyll'), '');

const sizes = {};
for (const file of readdirSync(join(site, 'Build')).filter(f => f.endsWith('.br'))) {
  const path = join(site, 'Build', file), data = brotliDecompressSync(readFileSync(path)), name = file.slice(0, -3);
  sizes[name] = data.length;
  writeFileSync(join(site, 'Build', name + '.gz'), gzipSync(data, { level: 9 }));
  rmSync(path);
}
writeFileSync(join(site, 'Build/sizes.json'), JSON.stringify(sizes));

const files = readdirSync(site, { recursive: true, withFileTypes: true }).filter(f => f.isFile()).map(f => join(f.parentPath, f.name));
const size = f => statSync(f).size;
const total = files.reduce((sum, f) => sum + size(f), 0);
console.log(`${files.length} files, ${(total / 1e6).toFixed(0)} MB`);
if (total > 1e9 || files.some(f => size(f) > 1e8)) throw new Error('Over a GitHub Pages limit: 1 GB in all, 100 MB per file');

const config = key => execFileSync('git', ['config', key], { cwd: here, encoding: 'utf8' }).trim();
git('init', '-q', '-b', 'upload');
git('remote', 'add', 'origin', config('remote.origin.url'));
git('config', 'user.name', config('user.name'));
git('config', 'user.email', config('user.email'));
git('config', 'http.postBuffer', '209715200');  // keeps git from chunked uploads, which some versions send empty
let part = [], bytes = 0;
const send = () => {
  git('add', '--', ...part);
  git('commit', '-qm', 'Publish the web build');
  git('push', '-qf', 'origin', 'upload:pages-upload');
  console.log(`sent ${(bytes / 1e6).toFixed(0)} MB`);
  part = []; bytes = 0;
};
for (const f of files) {
  if (part.length && bytes + size(f) > PART) send();
  part.push(f);
  bytes += size(f);
}
send();
git('push', '-qf', 'origin', 'upload:gh-pages');
git('push', '-q', 'origin', ':pages-upload');
rmSync(site, { recursive: true, force: true });
console.log('Published. GitHub needs a few minutes to show it.');
