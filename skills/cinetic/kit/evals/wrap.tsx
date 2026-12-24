// From the kit: npx remotion still evals/wrap.tsx Wrap out/wrap.png
import React from 'react';
import { Composition, Freeze, registerRoot } from 'remotion';
import { Words } from '../src/kit/type';

const lines = ['一句話，變成一部片。', '一鍵AI剪輯，立即成片。', '「字幕」をか\u3099く。', '中英文，Remotion字幕。'];
const width = 212;
const Cell = ({ text, by, rise = false }: { text: string; by: 'word' | 'char' | 'line'; rise?: boolean }) => {
  const ref = React.useRef<HTMLDivElement>(null);
  React.useLayoutEffect(() => {
    const cell = ref.current!;
    const box = cell.getBoundingClientRect();
    const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    const rows = new Map<number, string>();
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const content = node.textContent!;
      for (let i = 0; i < content.length; i++) {
        range.setStart(node, i);
        range.setEnd(node, i + 1);
        const r = range.getBoundingClientRect();
        if (r.left < box.left - 1 || r.right > box.right + 1) throw new Error(`${by} exceeds ${width}px for ${text}`);
        const y = Math.round(r.top);
        rows.set(y, (rows.get(y) ?? '') + content[i]);
      }
    }
    const actual = [...rows.values()];
    if (actual.length < 2 || actual.join('') !== text || actual.some(row => /^[。，」]|「$/u.test(row)) ||
        ['AI', 'Remotion'].some(word => text.includes(word) && !actual.some(row => row.includes(word)))) {
      throw new Error(`${by}: unexpected wrap ${JSON.stringify(actual)}`);
    }
  }, [text, by]);
  return <div ref={ref} style={{ width, background: '#eef2f4', margin: 8 }}>
    <Words by={by} text={text} width={width} arrive={rise ? 'rise' : 'cut'} gap={0}
      accent={[text]} accentStyle={{ color: '#0055ff' }} />
  </div>;
};
const Wrap = () => <Freeze frame={50}>
  <div style={{ flex: 1, background: 'white', font: '40px Arial, sans-serif' }}>
    {lines.map(text => <div key={text} style={{ display: 'flex', height: 160 }}>
      {(['word', 'char', 'line'] as const).map(by => <Cell key={by} text={text} by={by} />)}
      <Cell text={text} by="word" rise />
    </div>)}
  </div>
</Freeze>;
registerRoot(() => <Composition id="Wrap" component={Wrap} width={912} height={640} durationInFrames={60} fps={30} />);
