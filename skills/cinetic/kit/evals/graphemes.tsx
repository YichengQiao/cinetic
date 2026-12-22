// From the kit: npx remotion still evals/graphemes.tsx Graphemes out/graphemes.png
import React from 'react';
import { Composition, Freeze, registerRoot } from 'remotion';
import { Words } from '../src/kit/type';

// Each row has two visible characters. No particular font is needed to check the timing.
const rows = [['か\u3099', 'く'], ['น้ำ', 'ดี'], ['한', '글'], ['e\u0301', '!'], ['👩🏽‍💻', 'A'], ['𠮷', '野'], ['A', 'I']];
const Check = ({ pair, frame }: { pair: string[]; frame: number }) => {
  const ref = React.useRef<HTMLDivElement>(null);
  React.useLayoutEffect(() => {
    const visible = Array.from(ref.current!.querySelectorAll('span'))
      .filter((s) => !s.childElementCount && s.style.opacity === '1')
      .map((s) => s.textContent);
    const expected = pair.slice(0, frame < 10 ? 1 : 2);
    if (JSON.stringify(visible) !== JSON.stringify(expected)) {
      throw new Error(`Frame ${frame}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(visible)}`);
    }
  }, [pair, frame]);
  return (
    <div ref={ref} style={{ width: 200 }}>
      <Freeze frame={frame}>
        <Words text={pair.join('')} by="char" arrive="cut" times={[0, 10]} />
      </Freeze>
    </div>
  );
};

const Graphemes = () => (
  <div style={{ flex: 1, background: '#15171a', color: 'white', font: '48px sans-serif' }}>
    {rows.map((pair) => (
      <div key={pair[0]} style={{ display: 'flex', height: 80, alignItems: 'center' }}>
        {[0, 9, 10].map((frame) => <Check key={frame} pair={pair} frame={frame} />)}
      </div>
    ))}
  </div>
);
registerRoot(() => <Composition id="Graphemes" component={Graphemes} width={600} height={rows.length * 80} fps={30} durationInFrames={12} />);
