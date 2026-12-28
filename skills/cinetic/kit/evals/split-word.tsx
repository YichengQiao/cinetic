// From the kit: npx remotion still evals/split-word.tsx Split out/split.png
import React from 'react';
import { Composition, cancelRender, continueRender, delayRender, registerRoot } from 'remotion';
import { SplitWord } from '../src/kit/library/type/SplitWord';

const samples = [
  ['Map', 'ping', 3],
  ['東京𠮷', '野写真館', 3],
  ['𠮷野', '写真館', 2],
  ['Cafe\u0301', 'Club', 4],
  ['👩‍💻', 'Studio', 1],
] as const;

const Split = () => {
  const board = React.useRef<HTMLDivElement>(null);
  const [handle] = React.useState(() => delayRender('Check the measured halves'));
  React.useLayoutEffect(() => {
    const root = board.current!;
    // The spans appear after useTextLayout has measured both halves.
    const check = () => {
      if (root.querySelectorAll('span').length !== samples.length * 2) return;
      observer.disconnect();
      samples.forEach(([left, right], i) => {
        const halves = Array.from(root.children[i].querySelectorAll('span'))
          .sort((a, b) => a.offsetLeft - b.offsetLeft).map(el => el.textContent);
        if (halves[0] !== left || halves[1] !== right) {
          cancelRender(new Error(`Expected ${left} | ${right}, got ${JSON.stringify(halves)}`));
        }
      });
      continueRender(handle);
    };
    const observer = new MutationObserver(check);
    observer.observe(root, { childList: true, subtree: true });
    check();
    return () => observer.disconnect();
  }, [handle]);
  return (
    <div ref={board} style={{ background: 'white', flex: 1 }}>
      {samples.map(([left, right, split], i) => (
        <div key={left}>
          <SplitWord text={left + right} split={split} stagger={0} y={50 + i * 100} size={52} pictures={['logos/linear.svg']} />
        </div>
      ))}
    </div>
  );
};

registerRoot(() => <Composition id="Split" component={Split} width={640} height={500} fps={30} durationInFrames={1} />);
