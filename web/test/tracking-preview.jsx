import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import '../src/styles.css';
import '../src/pixel.css';
import { OrderScene } from '../src/OrderScene.jsx';
import { MotionButton } from '../src/PixelGenie.jsx';

/** Render independent, fixed examples in Vite only. No account, requests, storage or simulated clocks. */
function Preview() {
  const [motion, setMotion] = useState(true);
  const [reducedMotion, setReduced] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches);
  useEffect(() => {
    const media = matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setReduced(media.matches);
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);
  const animation = { motion: motion && !reducedMotion, reducedMotion, toggleMotion: () => setMotion(on => !on) };
  return <>
    <header><h1>Twiggy Genie <span>Tracking preview</span></h1><MotionButton {...animation} /></header>
    <p>Sample scenes only. No order is placed or tracked here.</p>
    <main>
      {['PREPARING','OUT_FOR_DELIVERY','PLACED','ACCEPTED','DELIVERED','CANCELLED'].map(status =>
        <OrderScene key={status} inline animation={animation}
          tracking={{ state: 'live', events: [{ status, order_id: 'EXAMPLE' }] }} />)}
    </main>
  </>;
}

createRoot(document.getElementById('root')).render(<Preview />);
