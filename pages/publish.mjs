// Publishes ThunderRally/Builds/Web to GitHub Pages: node pages/publish.mjs
// With --dry it only prepares the site in ThunderRally/Builds/Pages.
// Sends the site in parts, because GitHub refuses large pushes, then points gh-pages at the result.
import { execFileSync } from 'node:child_process';
import { cpSync, copyFileSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brotliDecompressSync, gzipSync } from 'node:zlib';

const here = dirname(fileURLToPath(import.meta.url)), builds = join(here, '../ThunderRally/Builds'), site = join(builds, 'Pages');
const PART = 95e6;
const git = (...args) => execFileSync('git', args, { cwd: site, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] }).trim();

rmSync(site, { recursive: true, force: true });
cpSync(join(builds, 'Web'), site, { recursive: true });
for (const file of ['unpack.mjs', 'unpack-track.js', 'brotli.js', 'phone-link.js', 'peerjs.js']) copyFileSync(join(here, file), join(site, file));
writeFileSync(join(site, '.nojekyll'), '');
for (const page of ['index.html', 'controller.html']) {
  const path = join(site, page);
  writeFileSync(path, readFileSync(path, 'utf8').replace('<head>', '<head>\n<script src="peerjs.js"></script>\n<script src="phone-link.js"></script>'));
}

const sizes = {};
for (const file of readdirSync(join(site, 'Build')).filter(f => f.endsWith('.br'))) {
  const path = join(site, 'Build', file), data = brotliDecompressSync(readFileSync(path)), name = file.slice(0, -3);
  sizes[name] = data.length;
  writeFileSync(join(site, 'Build', name + '.gz'), gzipSync(data, { level: 9 }));
  rmSync(path);
}
writeFileSync(join(site, 'Build/sizes.json'), JSON.stringify(sizes));

for (const f of readdirSync(join(site, 'StreamingAssets'), { recursive: true }).filter(f => f.endsWith('.br')))
  renameSync(join(site, 'StreamingAssets', f), join(site, 'StreamingAssets', f.replace(/br$/, 'brotli')));

const files = readdirSync(site, { recursive: true, withFileTypes: true }).filter(f => f.isFile()).map(f => join(f.parentPath, f.name));
const size = f => statSync(f).size;
const total = files.reduce((sum, f) => sum + size(f), 0);
console.log(`${files.length} files, ${(total / 1e6).toFixed(0)} MB`);
if (total > 1e9 || files.some(f => size(f) > 1e8)) throw new Error('Over a GitHub Pages limit: 1 GB in all, 100 MB per file');

if (process.argv.includes('--dry')) process.exit();

const config = key => execFileSync('git', ['config', key], { cwd: here, encoding: 'utf8' }).trim();
git('init', '-q', '-b', 'upload');
git('remote', 'add', 'origin', config('remote.origin.url'));
git('config', 'user.name', config('user.name'));
git('config', 'user.email', config('user.email'));
git('config', 'http.postBuffer', '209715200');  // keeps git from chunked uploads, which some versions send empty
try {
  // Knowing what is published lets git send only the files that changed.
  git('fetch', '-q', '--depth', '1', '--filter=blob:none', 'origin', 'gh-pages');
  git('update-ref', 'refs/heads/upload', 'FETCH_HEAD');
} catch { console.log('First time: sending everything'); }
let part = [], bytes = 0;
const send = () => {
  git('add', '--', ...part);
  git('commit', '-q', '--allow-empty', '-m', 'Publish the web build');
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
