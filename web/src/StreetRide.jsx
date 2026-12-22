import React from 'react';

/** Tile a night skyline exactly one scene width apart for a seamless, slower background layer. */
function Skyline() {
  return <g className="ride-skyline">
    {[0,160].map(x => <g key={x} transform={`translate(${x} 0)`}>
      <path fill="#574568" d="M0 36h8V18h3v-5h3v5h5v14h6v-8h14v11h5V17h13v14h14V13h7V8h3v5h8v15h14v-9h16v20h10V18h8v-6h3v6h6v11h14v29H0z"/>
      {[11,46,75,107,132].map(left => <path key={left} fill="#b17987" transform={`translate(${left} 0)`}
        d="M0 22h2v3H0zm4 0h2v3H4zm0 5h2v3H4zm-4 5h2v3H0z"/>)}
      <path fill="#2b2c49" d="M0 30h29v8h8V27h15v-4h2v4h6v16h13V32h26V21h9v-2h4v2h9v17h12v-8h27v30H0z"/>
      {[3,38,80,103,140].map((left,i) => <g key={left} transform={`translate(${left} ${i === 3 ? 24 : 34})`}>
        <path fill="#101e33" d="M0 0h14v11H0z"/>
        <path fill={i%2 ? '#faad69' : '#ce7c6e'} d="M1 1h3v4H1zm5 0h3v4H6zm5 0h2v4h-2zm-5 6h3v3H6zm-5 0h3v3H1z"/>
      </g>)}
    </g>)}
  </g>;
}

/** Pass lit lampposts, shrubs and lane markings at different rates to suggest forward movement. */
function Road() {
  return <>
    <path fill="#25243b" d="M0 57h160v23H0z"/>
    <g className="ride-lamps">
      {[0,160].map(x => <g key={x} transform={`translate(${x} 0)`}>
        <path fill="#213e42" d="M0 53h7v-4h4v-4h10v4h8v4h12v-3h7v-4h8v3h5v-5h12v4h5v5h11v-4h10v-4h10v4h8v4h17v-4h9v-4h12v5h5v8H0z"/>
        <path fill="#45806b" d="M12 45h8v3h-8zm32 5h7v2h-7zm19-6h8v2h-8zm39 1h6v2h-6zm42 0h8v3h-8z"/>
        <path fill="#1c1c30" d="M23 58V26h2v-3h3v-2h13v4H29v2h-3v31z"/>
        <path fill="#ffda89" d="M32 24h9v2h-9z"/>
        <path fill="#ffc279" opacity=".14" d="M32 26h9l12 30H19z"/>
        <path fill="#141d2d" d="M0 54h160v5H0z"/>
        <path fill="#77617f" d="M0 56h160v2H0z"/>
      </g>)}
    </g>
    <path fill="#43405b" d="M0 61h160v19H0z"/>
    <g className="ride-lanes">
      {Array.from({length:6},(_,i) => <path key={i} fill="#e8bf92" d={`M${i*40} 74h23v2H${i*40}z`}/>)}
    </g>
  </>;
}

/** Draw a tyre and rotating spokes with a fixed hub, positioned by the wheel's centre. */
function Wheel({ x }) {
  return <g transform={`translate(${x} 63)`}>
    <path fill="#131424" d="M-5-9H5v2h2v2h2V5H7v2H5v2H-5V7h-2V5h-2V-5h2v-2h2z"/>
    <path fill="#afbdc7" d="M-3-6h6v1h2v2h1v6H5v2H3v1h-6V5h-2V3h-1v-6h1v-2h2z"/>
    <path fill="#4a5069" d="M-2-5h4v1h2v2h1v4H4v2H2v1h-4V4h-2V2h-1v-4h1v-2h2z"/>
    <path className="ride-spokes" fill="#b7c8cb" d="M-1-5h2v4h4v2H1v4h-2V1h-4v-2h4z"/>
    <path fill="#f9c66b" d="M-2-2h4v4h-4z"/>
  </g>;
}

/** Draw the helmeted rider, insulated box, steering column and red step-through scooter. */
function Scooter() {
  return <>
    <path fill="#272539" d="M42 70h75v2H42z"/>
    <Wheel x={59} /><Wheel x={103} />
    <g className="ride-body">
      <path fill="#221c32" d="M42 27h24v23H42z"/>
      <path fill="#ea633e" d="M44 29h20v18H44z"/>
      <path fill="#ffab51" d="M44 29h20v5H44zm1 6h2v11h-2z"/>
      <path fill="#fff0bb" d="M50 38h9v3h-1v2h-7v-2h-1zm2-3h1v2h-1zm4 0h1v2h-1z"/>
      <path fill="#16192a" d="M46 47h34v6H46zM89 37h14v3h-6l10 22-4 2-11-23h-3z"/>
      <path fill="#9caabd" d="M99 51h4v6h2v7h-3v-5h-2z"/>
      <path fill="#a9373e" d="M43 58v-4h5v-4h28v3h5v6h11v-6h3V39h8v6h-3v10h-3v7h-3v2H74v-3h-4v-2H43z"/>
      <path fill="#fa7141" d="M43 56h3v-3h4v-2h23v3h4v4h-6v-2H52v3h-9zm30 4h21v-5h2V42h5v4h-2v9h-2v6H73zm21-5h4v-3h11v2h3v3H94z"/>
      <path fill="#ffb457" d="M51 52h17v2H51zm48 1h9v1h-9zm-4-12h4v6h-4z"/>
      <path fill="#f1bd92" d="M88 38h15v3H88z"/>
      <path fill="#e75643" d="M96 36h9v7h-9z"/>
      <path fill="#fff8bb" d="M102 37h4v5h-4z"/>
      <path fill="#ff514c" d="M41 53h4v4h-4z"/>
      <path fill="#282139" d="M75 41h12v3h5v5h-5v8h-6V47H68v-4z"/>
      <path fill="#595478" d="M73 42h12v2h4v3h-5v7h-3v-7H70z"/>
      <path fill="#f5dbb5" d="M81 54h5v2h5v3H80v-3h1z"/>
      <path fill="#1a2031" d="M65 44V34h3v-4h6v-4h10v8h4v3h7v6h-9v-2h-6v4z"/>
      <path fill="#328b83" d="M67 43v-8h3v-4h5v-3h7v8h5v2h5v3h-8v-2h-6v4z"/>
      <path fill="#74dbb1" d="M69 36v-3h3v-3h7v3h-5v3h-2v5h-3zm10-2h3v2h4v2h-4v-1h-3z"/>
      <path fill="#ffbb82" d="M91 37h5v4h-5z"/>
      <path className="ride-scarf" fill="#ffca55" d="M76 28h-8v-2H58v-3h6v1h9z"/>
      <g className="ride-head">
        <path fill="#201b30" d="M69 22V12h3V9h4V7h10v2h4v3h2v4h3v3h-3v6h-2v4H75v-3h-4v-4z"/>
        <path fill="#ffb576" d="M78 18h12v4h2v2h-3v3H79v-3h-3v-4h2z"/>
        <path fill="#331e31" d="M86 19h2v3h-2zm-8-1h3v7h2v3h-3v-3h-2zm7 6h4v1h-4z"/>
        <path fill="#ef774f" d="M82 22h3v2h-3z"/>
        <path fill="#d3403e" d="M70 20v-7h3v-3h4V8h9v2h3v3h2v3h3v2H78v6h-5v-4z"/>
        <path fill="#fb7742" d="M71 16v-3h2v-3h4V8h8v2h3v3h2v2H78v2h-5v-1z"/>
        <path fill="#ffdc85" d="M75 13v-2h3V9h5v2h-4v2zm-4 5h5v2h-5zm10-2h12v1H81z"/>
        <path fill="#3d3144" d="M73 20h5v4h-5z"/>
      </g>
    </g>
  </>;
}

/** Animate an illustrative night ride. The scenery never represents distance, location or delivery time. */
export function StreetRide() {
  return <>
    <path fill="#292947" d="M0 0h160v80H0z"/>
    <path fill="#44365d" d="M0 16h160v35H0z"/>
    <path fill="#925675" d="M0 30h160v17H0z"/>
    <path fill="#ffe59f" d="M125 6h8v2h3v3h2v7h-2v3h-3v2h-8v-2h-3v-3h-2v-7h2V8h3z"/>
    <path fill="#f7e2bb" d="M7 8h2v2H7zm24 1h2v2h-2zm20-5h2v2h-2zm-8 12h1v1h-1zm60-10h2v2h-2zm47 3h2v2h-2z"/>
    <Skyline />
    <Road />
    <path fill="#ffda8a" opacity=".17" d="M106 38l54-4v26l-54-18z"/>
    <g className="ride-streaks" fill="#fff2c6">
      <path d="M26 34h12v1H26zm5 6h8v1h-8zm-10 8h15v1H21z"/>
    </g>
    <Scooter />
  </>;
}
