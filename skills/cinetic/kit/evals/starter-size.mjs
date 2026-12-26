// From the kit after npm ci: node evals/starter-size.mjs
import { bundle } from '@remotion/bundler';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

fs.mkdirSync('out', { recursive: true });
const cwd = fs.mkdtempSync(path.resolve('out', 'starter-'));
execFileSync(process.execPath, ['scripts/new-film.mjs', cwd, '--no-install']);
const cli = path.resolve('node_modules/@remotion/cli/remotion-cli.js');
const browser = process.env.CINETIC_BROWSER;
// Bundle once. A fresh scaffold cannot reuse another film's webpack cache.
const entry = await bundle({ entryPoint: path.join(cwd, 'src/index.ts'), rootDir: cwd,
  outDir: path.join(cwd, 'build'), enableCaching: false });
for (const [w, h] of [[540, 960], [720, 720], [1920, 1080]]) {
  // The final frame has the largest push. Measure the title against the light ground.
  const file = `${w}x${h}.png`;
  execFileSync(process.execPath, [cli, 'still', entry, 'main', file, '--frame=89',
    `--width=${w}`, `--height=${h}`, '--log=error', ...(browser ? [`--browser-executable=${browser}`] : [])],
    { cwd, stdio: 'inherit' });
  const gray = execFileSync('ffmpeg', ['-v', 'error', '-i', file, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
    { cwd, maxBuffer: 3 * 1024 * 1024 });
  assert.equal(gray.length, w * h);
  let left = w, right = -1, top = h, bottom = -1;
  for (let i = 0; i < gray.length; i++) {
    if (gray[i] >= 128) continue;
    left = Math.min(left, i % w);
    right = Math.max(right, i % w);
    top = Math.min(top, Math.floor(i / w));
    bottom = Math.max(bottom, Math.floor(i / w));
  }
  const center = h * (h > w ? 0.46 : 0.5);
  const side = Math.round(w * 0.08);
  assert.ok(right - left > w * 0.4, `${file}: missing or undersized title`);
  assert.ok(Math.abs((top + bottom) / 2 - center) < h * 0.04, `${file}: title spans y=${top}..${bottom}`);
  assert.ok(left >= side && right < w - side, `${file}: title spans x=${left}..${right}`);
}
