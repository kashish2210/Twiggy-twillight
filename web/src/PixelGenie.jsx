import React, { memo, useEffect, useId, useRef, useState } from 'react';
import { NoodleBowl, PixelIcon } from './PixelArt.jsx';

const phrases = [
  'TWIGGY GENIE  +  ', 'DOSA  /  MOMOS  /  RAMEN  /  ', 'TWIGGY GENIE  *  ',
  'CHAI  +  BIRYANI  +  PIZZA  +  ', 'TWIGGY GENIE  /  ', 'TACOS  *  IDLI  *  NOODLES  *  ',
  'TWIGGY GENIE  +  ', 'CHILLI  /  GARLIC  /  GINGER  /  ', 'TWIGGY GENIE  *  ',
];

/** Fit fixed decorative copy to concentric paths. No conversation or menu data enters the artwork. */
export const LetterRings = memo(function LetterRings() {
  const id = useId();
  return <span className="letter-rings" aria-hidden="true">
    {phrases.map((phrase, index) => {
      const radius = 106 + index * 30;
      const half = radius + 20;
      const length = 2 * Math.PI * radius;
      const fontSize = 11 + index * .72;
      const count = Math.round(length / (phrase.length * fontSize * .70));
      const pathId = id + '-orbit-' + index;
      return <svg key={index} className="orbit" viewBox={[-half,-half,2*half,2*half].join(' ')} style={{
        '--diameter': half / 420,
        animationDuration: (68 + 9 * index) + 's', animationDirection: index % 2 ? 'reverse' : 'normal',
        animationDelay: (-index * 7) + 's',
      }}>
        <defs><path id={pathId} d={`M0 -${radius}a${radius} ${radius} 0 1 1 0 ${2*radius}a${radius} ${radius} 0 1 1 0 ${-2*radius}`}/></defs>
        <circle r={radius - 13} fill="none" stroke="currentColor" strokeOpacity=".42" strokeDasharray="1.5 8"/>
        <text fontSize={fontSize} fill="currentColor" style={{ whiteSpace:'pre' }}>
          <textPath href={'#' + pathId} textLength={length - 3} lengthAdjust="spacingAndGlyphs">
            {phrase.repeat(count)}
          </textPath>
        </text>
      </svg>;
    })}
  </span>;
});

/** Ease the CSS orbits to a new speed on interaction. Preserve their phase and stop scheduling frames at rest. */
function useOrbitSpeed(stage, speed) {
  useEffect(() => {
    const rotations = [...stage.current.querySelectorAll('.orbit')].flatMap(el => el.getAnimations?.() ?? []);
    if (!rotations.length) return;
    const from = rotations[0].playbackRate;
    if (from === speed) return;
    let frame;
    const start = performance.now();
    /** Ramp up over 450 ms and coast down over 900 ms using the browser's frame clock. */
    function ease(now) {
      const t = Math.min(1, Math.max(0, (now - start) / (speed > from ? 450 : 900)));
      const rate = speed + (from - speed) * (1 - t) ** 3;
      rotations.forEach(animation => animation.updatePlaybackRate?.(rate));
      if (t < 1) frame = requestAnimationFrame(ease);
    }
    frame = requestAnimationFrame(ease);
    return () => cancelAnimationFrame(frame);
  }, [stage, speed]);
}

/** Offer a persistent pause switch unless the operating system already suppresses motion. */
export function MotionButton({ motion, toggleMotion, reducedMotion }) {
  if (reducedMotion) return null;
  const label = motion ? 'Pause pixel animation' : 'Play pixel animation';
  return <button className="motion-toggle" type="button" title={label} aria-label={label} onClick={toggleMotion}>
    <PixelIcon name={motion ? 'pause' : 'play'} />
  </button>;
}

/** Show the full welcome toy or its compact chat version. Holding and tapping are strictly local gestures.
 * Only a new completed reply number triggers an automatic smile. Ending a failed request does not count.
 */
export function PixelGenie({ compact = false, working = false, replyTurn = 0, motion }) {
  const stage = useRef(null);
  const [held, setHeld] = useState(false);
  const [burst, setBurst] = useState(false);
  const timer = useRef(null);
  const previousTurn = useRef(replyTurn);
  const excited = held || burst;
  useOrbitSpeed(stage, !motion ? 1 : excited ? 14 : working ? 5 : 1);

  /** Keep a short tap visible and prevent repeated presses from leaving timers behind. */
  function pulse() {
    clearTimeout(timer.current);
    setBurst(true);
    timer.current = setTimeout(() => setBurst(false), 650);
  }

  useEffect(() => {
    if (replyTurn > previousTurn.current && motion) pulse();
    previousTurn.current = replyTurn;
  }, [replyTurn, motion]);
  useEffect(() => {
    const cancel = () => setHeld(false);
    window.addEventListener('blur', cancel);
    return () => {
      window.removeEventListener('blur', cancel);
      clearTimeout(timer.current);
    };
  }, []);

  /** Capture the primary pointer so releasing outside the bowl also ends the hold. */
  function startHold(event) {
    if (event.button !== 0 || !event.isPrimary) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    setHeld(true);
  }

  /** Support a sustained press with Space or Enter, leaving other keyboard shortcuts alone. */
  function keyboard(event) {
    if (event.key !== ' ' && event.key !== 'Enter') return;
    event.preventDefault();
    if (event.repeat) return;
    setHeld(event.type === 'keydown');
    if (event.type === 'keyup') pulse();
  }

  return <div ref={stage} className={'pixel-stage' + (compact ? ' mini' : '')}
    data-motion={motion ? 'play' : 'stop'} data-energy={excited ? 'burst' : working ? 'busy' : 'idle'}>
    {compact ? <span className="mini-orbits" aria-hidden="true"><i className="orbit"/><i className="orbit"/></span> : <LetterRings />}
    <button className="bowl-control" type="button" aria-label="Play with Genie’s bowl"
      title={compact ? 'Press and hold to play with Genie' : undefined}
      onPointerDown={startHold} onPointerUp={() => setHeld(false)} onPointerCancel={() => setHeld(false)}
      onLostPointerCapture={() => setHeld(false)} onContextMenu={event => event.preventDefault()}
      onKeyDown={keyboard} onKeyUp={keyboard} onBlur={() => setHeld(false)} onClick={pulse}>
      <span className="sprite" aria-hidden="true">
        <NoodleBowl />
        {[0,1,2,3,4,5].map(i => <PixelIcon name="pixel" key={i}/>)}
      </span>
      {!compact && <span className="hold-label" aria-hidden="true">{held ? 'RELEASE' : 'CLICK & HOLD'}</span>}
    </button>
  </div>;
}
