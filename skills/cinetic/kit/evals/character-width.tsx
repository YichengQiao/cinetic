// From the kit: npx remotion still evals/character-width.tsx CharacterWidth out/characters.png
import React from 'react';
import { Composition, Freeze, registerRoot } from 'remotion';
import { Words } from '../src/kit/type';

const width = 190;
const lines = ['一句話，變成一部片。', '一鍵「AI」剪輯。', '「字幕」をか\u3099く。', '今天发布CineticStudio。', '내가만든영상입니다.'];

const Cell = ({ text, frame }: { text: string; frame: number }) => {
  const ref = React.useRef<HTMLDivElement>(null);
  const parts = Array.from(new Intl.Segmenter(undefined, { granularity: 'grapheme' }).segment(text), p => p.segment);
  React.useLayoutEffect(() => {
    const cell = ref.current!;
    const box = cell.getBoundingClientRect();
    const rows = new Map<number, string>();
    const units = Array.from(cell.querySelectorAll('span')).filter(s => s.style.opacity !== '');
    const visible = units.filter(s => s.style.opacity === '1').map(s => s.textContent).join('');
    if (cell.textContent !== text || visible !== parts.slice(0, 1 + Math.floor(frame / 3)).join('')) {
      throw new Error('The width changed character timing or text for ' + text);
    }
    for (const unit of units) {
      const r = unit.getBoundingClientRect();
      if (r.left < box.left - 1 || r.right > box.right + 1) throw new Error('Outside the box: ' + text);
      const y = Math.round(r.bottom);
      rows.set(y, (rows.get(y) ?? '') + unit.textContent);
    }
    const actual = [...rows.values()];
    if (actual.length < 2 || actual.some(row => /^[。，」.]|「$/u.test(row)) ||
        (text.includes('AI') && !actual.some(row => row.includes('「AI」')))) {
      throw new Error('Unexpected line break: ' + JSON.stringify(actual));
    }
  }, [frame, text]);
  return <div ref={ref} style={{ width, margin: 12, background: '#edf1f4' }}>
    <Freeze frame={frame}>
      <Words text={text} width={width} by="char" arrive="cut" times={parts.map((_, i) => i * 3)} />
    </Freeze>
  </div>;
};

const CharacterWidth = () => <div style={{ flex: 1, background: 'white', font: '36px Arial, sans-serif' }}>
  {lines.map(text => <div key={text} style={{ display: 'flex', height: 190 }}>
    {[11, 12, 75].map(frame => <Cell key={frame} text={text} frame={frame} />)}
  </div>)}
</div>;
registerRoot(() => <Composition id="CharacterWidth" component={CharacterWidth} width={642} height={950} fps={30} durationInFrames={90} />);
