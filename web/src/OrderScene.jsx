import React from 'react';
import { MotionButton } from './PixelGenie.jsx';
import { orderScene } from './tracking.js';
import { StreetRide } from './StreetRide.jsx';
import './tracking.css';

/** Build a tiled kitchen with warm lights, condiment jars and a wooden service counter. */
function Kitchen() {
  return <>
    <path fill="#243239" d="M0 0h160v80H0z"/>
    {Array.from({length:7}, (_,i) => <g key={i} transform={`translate(${i%2 ? -10 : 0} ${i*9})`}>
      {Array.from({length:9}, (_,j) => <path key={j} transform={`translate(${j*20} 0)`}
        fill={['#37464a','#3c4d4e','#33454a'][(i+j*2)%3]} d="M0 0h19v8H0z"/>)}
    </g>)}
    <path fill="#151c2b" opacity=".55" d="M0 0h160v6H0zM0 7h38v21H0zm126 0h34v20h-34z"/>
    {[3,15,27,130,142,154].map((x,i) => <g key={x} transform={`translate(${x} 10)`}>
      <path fill="#202435" d="M0 3h2V0h5v3h2v10H0z"/>
      <path fill={['#de6d43','#7eaf73','#e0a15a'][i%3]} d="M1 5h7v7H1z"/>
      <path fill="#f2dfaf" d="M2 0h5v2H2zm0 6h1v4H2zm3 2h3v2H5z"/>
    </g>)}
    <path fill="#90604c" d="M0 22h39v4H0zm125 0h35v4h-35z"/>
    <path fill="#df9462" d="M0 22h39v1H0zm125 0h35v1h-35z"/>
    <path fill="#171925" d="M99 0h3v5h5v3h3v3h2v3H89v-3h2V8h3V5h5z"/>
    <path fill="#df6942" d="M95 6h11v3h3v2H92V9h3z"/>
    <path fill="#ffdd84" d="M92 12h17v2H92zm4 2h9v2h-9z"/>
    <path fill="#ffc561" opacity=".1" d="M93 15h15l21 47H72z"/>
    <path fill="#18212d" d="M0 59h160v21H0z"/>
    <path fill="#c47b52" d="M0 61h160v6H0z"/>
    <path fill="#ffd18c" d="M0 61h160v2H0z"/>
    <path fill="#694038" d="M0 69h160v11H0z"/>
    {Array.from({length:10}, (_,i) => <path key={i} transform={`translate(${16*i} 0)`}
      fill="#92543e" d="M0 70h14v10H0z"/>)}
    <path fill="#f3cd87" d="M8 48h19v5H8zm1 6h17v5H9z"/>
    <path fill="#ba7954" d="M10 51h15v2H10zm0 6h14v2H10z"/>
    <path fill="#222335" d="M132 45h19v16h-19z"/>
    <path fill="#bb6546" d="M134 47h15v13h-15z"/>
    <path fill="#f59458" d="M135 48h3v11h-3z"/>
    <path fill="#55935e" d="M139 46V35h4v6h3v-5h8v5h-4v3h-5v2z"/>
    <path fill="#a1ca67" d="M138 44h-5v-3h-4v-6h6v3h4v5h2v3h-3zm4-14h6v6h-3v4h-3z"/>
  </>;
}

/** Draw the cook checking a ticket or turning the pan. The hand and handle pivot together. */
function Cook({ preparing }) {
  return <>
    <path fill="#241e2c" d="M38 61V48h4v-5h6v-4h19v5h6v5h4v12z"/>
    <path fill="#c3ceda" d="M40 61V49h3v-4h7v-4h15v4h6v5h4v11z"/>
    <path fill="#fff4da" d="M45 60V47h8v-3h11v3h5v13z"/>
    <path fill="#573648" d="M57 51h2v2h-2zm6 0h2v2h-2zm-6 5h2v2h-2zm6 0h2v2h-2z"/>
    <g className="cook-head">
      <path fill="#291d2c" d="M43 19h27v5h2v7h3v5h-4v5h-4v2H52v-2h-4v-4h-5v-3h-2V24h2z"/>
      <path fill="#b36343" d="M47 24h22v7h4v4h-4v5H54v-2h-6v-3h-5v-5h4z"/>
      <path fill="#ffb476" d="M52 25h17v7h4v2h-4v5H56v-2h-4zM44 31h5v4h-5z"/>
      <path fill="#4a2a2b" d="M43 22h14v4h-4v3h-3v4h-3v-4h-4z"/>
      <path fill="#261b29" d="M57 27h5v2h-5zm9 0h3v2h-3zm2 8h2v2h-5v-1h-3v1h-5v-2h2v-1h8z"/>
      <path className="cook-eyes" fill="#261b29" d="M59 30h2v3h-2zm8 0h2v3h-2z"/>
      <path fill="#e57759" d="M53 33h4v2h-4z"/>
      <path fill="#231f31" d="M41 25v-6h-4v-3h-2V9h3V6h7V4h5V2h10v2h5v2h7v3h3v7h-2v3h-3v6z"/>
      <path fill="#c0c6d9" d="M43 23v-6h-4v-2h-2v-5h3V8h7V6h5V4h7v2h5v2h7v2h2v5h-2v2h-3v6z"/>
      <path fill="#fff8df" d="M41 15v-2h-2v-3h3V8h6V6h4V4h7v2h5v2h6v2h3v4h-3v2h-4v3h-3v-5h-2v5h-7v-4h-2v4h-5v-4zM44 20h24v2H44z"/>
      <path fill="#ef5944" d="M47 40h6v1h5v2h6v-1h4v3h-6v2h-5v-2h-6v-2h-4z"/>
    </g>
    <path fill="#9cabbc" d="M42 53h11v3h8v5H42z"/>
    <path fill="#ffb176" d="M51 56h9v2h3v3H51z"/>
    {preparing ? <Wok /> : <g className="cook-ticket">
      <path fill="#352439" d="M76 29h26v30H76z"/>
      <path fill="#fff4d5" d="M78 30h22v27H78z"/>
      <path fill="#c08d70" d="M81 34h15v2H81zm0 4h9v1h-9zm0 14h14v2H81z"/>
      <path fill="#357950" d="M83 45h3v2h2v-2h2v-2h2v-2h3v4h-2v2h-2v2h-2v2h-4v-2h-2z"/>
      <path fill="#ffb476" d="M71 47h10v7H71z"/>
      <path fill="#fff4da" d="M66 49h7v7h-7z"/>
      <path fill="#ffdf88" d="M109 33h3v4h4v3h-4v4h-3v-4h-4v-3h4zm8-6h3v3h-3z"/>
    </g>}
  </>;
}

/** Animate flames, vegetables, steam and the chef's wrist on one toss cycle. */
function Wok() {
  return <>
    <path fill="#222130" d="M82 58h41v6H82z"/>
    <path fill="#79819a" d="M84 60h37v2H84z"/>
    <path fill="#e36e3d" d="M113 60h4v2h-4z"/>
    <g className="gas-flame">
      <path fill="#ef5635" d="M87 56v-6h4v3h3v-7h3v3h4v4h3v-4h5v4h4v-4h4v7h-3v2H90v-2z"/>
      <path fill="#ffda5a" d="M92 58v-4h4v-3h2v4h6v-2h3v-2h2v4h4v3z"/>
    </g>
    <g className="wok-steam" fill="#fff7ce">
      <path d="M101 39v-4h-3v-6h3v-4h2v5h-2v4h2v5zm8-4v-6h2v-5h2v6h-2v5z"/>
    </g>
    <g className="pan-toss">
      <path fill="#9b6654" d="M69 43h11v2h9v3h-9v-1H69z"/>
      <path fill="#ffab6a" d="M68 42h7v1h3v6h-7v-2h-3z"/>
      <path fill="#fff0df" d="M64 43h6v7h-6z"/>
      <path fill="#c5bfd0" d="M66 49h5v2h-5z"/>
      <g className="wok-veg">
        <path fill="#91cc56" d="M89 43h6v5h-6zm14-3h6v5h-6zm11 3h4v5h-4z"/>
        <path fill="#ff7950" d="M97 42h5v5h-5zm12 2h4v4h-4z"/>
        <path fill="#ffdc6a" d="M93 45h5v3h-5zm12 0h4v3h-4zm5-7h3v3h-3z"/>
      </g>
      <path fill="#181b2d" d="M83 46h39v4h-3v2h-3v2h-5v2H93v-2h-4v-2h-3v-2h-3z"/>
      <path fill="#52566f" d="M86 48h32v2h-5v2H93v-2h-7z"/>
      <path fill="#a0afc4" d="M83 46h38v2H83z"/>
    </g>
  </>;
}

/** Show the kitchen's order printer or a crossed ticket for an actual cancellation. */
function Ticket({ cancelled }) {
  return <>
    <path fill="#242031" d="M54 60V34h4v-4h44v4h4v26z"/>
    <path fill="#626478" d="M56 58V35h4v-3h40v3h4v23z"/>
    <path fill="#383c53" d="M57 43h46v14H57z"/>
    <path fill="#131624" d="M62 35h36v5H62z"/>
    <g className="order-slip">
      <path fill="#e9be92" d="M66 7h28v31H66z"/>
      <path fill="#fff0cc" d="M67 5h4v2h4V5h4v2h4V5h4v2h4V5h2v31H67z"/>
      <path fill="#ab7459" d="M70 11h20v2H70zm0 5h14v2H70zm0 5h20v2H70zm0 5h11v2H70zm0 5h20v1H70z"/>
    </g>
    <path fill="#383c53" d="M64 40h32v10H64z"/>
    <path fill="#17182a" d="M62 38h36v2H62z"/>
    <path fill={cancelled ? '#ff7165' : '#9cdd84'} d="M93 48h6v4h-6z"/>
    {cancelled && <g><path fill="#a93845" d="M86 15h21v21H86z"/><path fill="#ffe6cb" d="M90 19h4v4h5v-4h4v4h-4v5h4v4h-4v-4h-5v4h-4v-4h4v-5h-4z"/></g>}
  </>;
}

/** The delivered state is a stationary doorstep. It never appears based on elapsed animation time. */
function Doorstep() {
  return <>
    <path fill="#384459" d="M0 0h160v80H0z"/>
    {Array.from({length:7},(_,i) => <path key={i} fill="#283449" d={`M0 ${i*9}h160v2H0z`}/>)}
    <path fill="#231f32" d="M51 63V0h58v63zM7 8h32v36H7zm115 0h32v36h-32z"/>
    {[10,125].map(x=><g key={x} transform={`translate(${x} 11)`}>
      <path fill="#ffb663" d="M0 0h11v12H0zm15 0h11v12H15zM0 16h11v12H0zm15 0h11v12H15z"/>
      <path fill="#ffe299" d="M0 0h11v4H0zm15 0h11v4H15z"/>
    </g>)}
    <path fill="#a95843" d="M55 0h50v60H55z"/>
    <path fill="#763f3d" d="M60 4h40v21H60zm0 25h40v27H60z"/>
    <path fill="#502f38" d="M0 58h160v22H0z"/>
    <path fill="#945846" d="M0 60h160v7H0zm0 10h160v7H0z"/>
    <path fill="#edac60" d="M46 61h68v9H46zm49-33h5v5h-5z"/>
    <path fill="#332432" d="M59 63V34h10v-8h3v-3h16v3h3v8h9v29z" fillRule="evenodd"/>
    <path fill="#81463d" d="M74 27h12v7H74z"/>
    <path fill="#ffb359" d="M61 36h37v25H61z"/>
    <path fill="#ffd88a" d="M61 36h37v3H61zm2 4h3v16h-3zM71 27h2v7h-2zm16 0h2v7h-2zm-14-2h14v2H73z"/>
    <path fill="#c16c38" d="M92 39h6v22h-6z"/>
    <path fill="#512d30" d="M70 45h3v5h-3zm13 0h3v5h-3zm-8 6h2v2h3v-2h2v3h-2v1h-3v-1h-2z"/>
    <path fill="#ffedab" d="M45 28h3v4h4v3h-4v4h-3v-4h-4v-3h4zm65 10h3v4h4v3h-4v4h-3v-4h-4v-3h4z"/>
    {[12,126].map(x=><g key={x} transform={`translate(${x} 42)`}>
      <path fill="#508762" d="M9 15H4v-4H0V4h6v3h3V0h5v10h2V6h6v7h-5v3H9z"/>
      <path fill="#a3c65e" d="M0 4h6v3H0zm10-4h4v5h-4zm6 6h6v3h-6z"/>
      <path fill="#dd7046" d="M3 14h16v4h-2v7H5v-7H3z"/>
    </g>)}
  </>;
}

/** Select the illustration solely from the latest verified stream event. Share motion controls with chat. */
export function OrderScene({ tracking, animation, inline = false, expectedId }) {
  const scene = orderScene(tracking, animation.motion, expectedId);
  if (!scene) return null;
  const { status, label, moving, connection } = scene;
  return <figure className="order-scene" data-status={status} data-moving={moving} data-live={connection === 'Live'}>
    <svg key={status} viewBox="0 0 160 80" shapeRendering="crispEdges" aria-hidden="true">
      {status === 'OUT_FOR_DELIVERY' ? <StreetRide /> : status === 'DELIVERED' ? <Doorstep /> : <>
        <Kitchen />
        {status === 'PLACED' || status === 'CANCELLED'
          ? <Ticket cancelled={status === 'CANCELLED'} /> : <Cook preparing={status === 'PREPARING'} />}
      </>}
    </svg>
    <figcaption>
      <div role="status" aria-atomic="true">
        <strong>{label}</strong>
        {connection !== 'Complete' && <span className="scene-stream">{connection}</span>}
      </div>
      {!inline && connection === 'Live' && <MotionButton {...animation} />}
    </figcaption>
  </figure>;
}
