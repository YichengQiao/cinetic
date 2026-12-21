// Run from the kit after npm ci: node evals/caret-viewport.mjs
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

fs.mkdirSync('out', { recursive: true });
const dir = fs.mkdtempSync(path.join('out', 'caret-'));
const entry = path.join(dir, 'entry.tsx');
const image = path.join(dir, 'caret.png');
fs.writeFileSync(entry, `
  import React from 'react';
  import { Composition, Freeze, registerRoot, Sequence } from 'remotion';
  import { CaretCam } from '../../src/kit/library/camera/CaretCam';

  const prompt = '一句話，變成一部片。用中文記錄每次靈感，讓每個想法都被看見。';
  const Cases = () => <>
    <style>{'span { background: red !important }'}</style>
    {[37, 88, 29].map((frame, i) => (
      <div key={frame} style={{ position: 'absolute', top: i * 320, width: 540, height: 320, overflow: 'hidden', background: '#eee' }}>
        <Freeze frame={frame}><Sequence layout="none" width={540} height={320}>
          <CaretCam at={0} text={i === 2 ? 'AVATAR'.repeat(7) : prompt} size={162} wideSize={16} />
        </Sequence></Freeze>
      </div>
    ))}
  </>;
  registerRoot(() => <Composition id="Cases" component={Cases} width={540} height={960} fps={30} durationInFrames={100} />);
`);

const browser = process.env.CINETIC_BROWSER;
execFileSync(process.execPath, ['node_modules/@remotion/cli/remotion-cli.js', 'still', entry, 'Cases', image,
  ...(browser ? ['--browser-executable=' + browser] : []), '--log=error'], { stdio: 'inherit' });
const rgb = execFileSync('ffmpeg', ['-v', 'error', '-i', image, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
  { maxBuffer: 2 * 1024 * 1024 });
const rows = [0, 0, 0];
for (let i = 0; i < rgb.length; i += 3) {
  if (rgb[i] - rgb[i + 1] > 90) rows[Math.floor(i / (3 * 540 * 320))]++;
}
assert.ok(rows.every((n) => n > 0), `Missing caret (macro, wide, kerned pair): ${rows} red pixels in ${image}`);
