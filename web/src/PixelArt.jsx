import React from 'react';

/** Original 16-unit pixel icons. Labels live in the surrounding controls. */
const icons = {
  menu: <path d="M1 2h14v2H1zm0 5h14v2H1zm0 5h14v2H1z" />,
  plus: <path d="M7 1h2v6h6v2H9v6H7V9H1V7h6z" />,
  next: <path d="M8 2h2v2h2v2h2v1h1v2h-1v1h-2v2h-2v2H8v-2h2v-2h2V9H1V7h11V6h-2V4H8z" />,
  send: <path d="M7 1h2v2h2v2h2v2h2v2h-3V7h-2V5H9v10H7V5H6v2H4v2H1V7h2V5h2V3h2z" />,
  pin: <path fillRule="evenodd" d="M5 0h6v2h2v2h1v5h-2v2h-1v2H9v2H7v-2H5v-2H4V9H2V4h1V2h2zm0 3v1H4v4h1v2h2v2h2v-2h2V8h1V4h-1V3h-1V2H6v1zm2 2h2v2H7z" />,
  basket: <path fillRule="evenodd" d="M6 0h4v1h1v1h1v3h3v10H1V5h3V2h1V1h1zm0 2v3h4V2zM3 7v6h10V7h-1v2h-2V7H6v2H4V7z" />,
  settings: <path fillRule="evenodd" d="M6 0h4v2h2V1h2v1h1v2h-1v2h2v4h-2v2h1v2h-1v1h-2v-1h-2v2H6v-2H4v1H2v-1H1v-2h1v-2H0V6h2V4H1V2h1V1h2v1h2zm0 4v1H5v1H4v4h1v1h1v1h4v-1h1v-1h1V6h-1V5h-1V4zm1 2h2v1h1v2H9v1H7V9H6V7h1z" />,
  book: <path fillRule="evenodd" d="M1 2h5v1h1v1h2V3h1V2h5v11h-5v1H9v1H7v-1H6v-1H1zm2 2v7h3v1h1V6H6V5H5V4zm8 0v1h-1v1H9v6h1v-1h3V4z" />,
  chat: <path fillRule="evenodd" d="M2 1h12v1h2v9h-2v1H7v1H5v2H2v-3H0V2h2zm0 2v7h2v2h1v-2h9V3zm2 2h8v1H4zm0 2h5v1H4z" />,
  heart: <path fillRule="evenodd" d="M2 2h5v2h2V2h5v2h2v5h-2v2h-2v2h-2v2H6v-2H4v-2H2V9H0V4h2zm0 2v4h2v2h2v2h1v1h2v-1h1v-2h2V8h2V4h-4v2H6V4z" />,
  bolt: <path d="M7 0h6v2h-1v2h-2v2h4v2h-2v2h-2v2H8v2H6v2H4v-3h1v-3H2V8h1V6h1V4h1V2h2z" />,
  home: <path fillRule="evenodd" d="M7 1h2v1h2v2h2v2h2v2h1v1h-2v6H2V9H0V8h1V6h2V4h2V2h2zm0 3v1H5v2H4v6h2V9h4v4h2V7h-1V5H9V4z" />,
  clock: <path fillRule="evenodd" d="M5 0h6v1h2v2h2v2h1v6h-1v2h-2v2h-2v1H5v-1H3v-2H1v-2H0V5h1V3h2V1h2zm0 2v1H3v2H2v6h1v2h2v1h6v-1h2v-2h1V5h-1V3h-2V2zm2 2h2v4h3v2H7z" />,
  shield: <path fillRule="evenodd" d="M6 0h4v1h3v1h2v8h-2v2h-2v2H9v2H7v-2H5v-2H3v-2H1V2h2V1h3zm0 2v1H3v6h2v2h2v2h2v-2h2V9h2V3h-3V2zm4 3h2v2h-2v1H9v2H7V9H6V8H4V6h2v1h2V6h2z" />,
  pause: <path d="M3 2h3v12H3zm7 0h3v12h-3z" />,
  play: <path d="M3 1h2v1h2v1h2v2h2v1h2v1h2v2h-2v1h-2v1H9v2H7v1H5v1H3z" />,
  pixel: <path fill="currentColor" fillRule="evenodd" d="M6 1h2v4h2v2h3v2h-3v2H8v4H6v-4H4V9H1V7h3V5h2zM6 7v2h2V7zm6-6h1V0h1v1h2v1h-2v2h-1V2h-1zm0 11h2v2h-2z" />,
  spice: <>
    <path fill="#88c254" d="M10 4h1V2h1V1h2v1h1v1h-2v3h-3z" />
    <path fill="#c33735" d="M8 4h4v1h2v4h-1v2h-2v1H9v1H6v1H1v-2h3v-1h2V9h1V6h1z"/>
    <path fill="#ff664b" d="M8 4h3v1h1v3h-1v2H9v1H7v1H5v1H1v-1h3v-1h2V9h1V6h1z"/>
    <path fill="#ffe4ac" d="M9 5h2v1h-1v2H9zM7 9h1v1H7z"/>
  </>,
  veg: <>
    <path fill="#4e9756" d="M5 14H3v-2H2V8H1V4h4V3h5v1h4v4h-1v3h-2v2H8v1H6v2H4z"/>
    <path fill="#96d26a" d="M3 10V8H2V5H1V2h4v1h2v2h2V3h3V2h3v5h-1v2h-2v2H9v1H5v-2z"/>
    <path fill="#d0ee8b" d="M2 3h2v2h1v2h1v3H5V8H4V6H3V5H2zm5 6h1V7h2V5h2V4h2v1h-1v1h-2v2h-1v1H9v2H7z"/>
    <path fill="#337350" d="M5 14h1v-3h1V9h1V7h1v3H8v2H7v2z"/>
  </>,
  quick: <>
    <path fill="#ed9138" d="M7 1h6v2h-1v2h-1v1h3v2h-2v2h-2v2H8v2H6v1H4v-2h1v-3H2V8h2V6h1V4h1V3h1z"/>
    <path fill="#ffda63" d="M7 1h5v1h-1v2h-1v2H9v1h4v1h-2v2H9v2H7v1H6v1H4v-1h1v-2h1V9H2V8h1V6h2V4h1V3h1z"/>
    <path fill="#fff1bc" d="M7 1h3v1H8v2H7v2H5V4h1V3h1z"/>
  </>,
  bag: <>
    <path fill="#b16939" d="M6 1h4v1h1v3h2v1h1v7h-1v1h-1v1H3v-1H2V5h3V2h1zm1 2v2h2V3z" fillRule="evenodd"/>
    <path fill="#ffd295" d="M6 1h4v1H6zM5 2h1v3H5zm5 0h1v3h-1zM2 5h11v1H2z"/>
    <path fill="#f7a854" d="M2 6h10v8H2zM13 7h1v6h-1z"/>
    <path fill="#fff0bf" d="M3 6h1v5H3z"/>
    <path fill="#542d23" d="M5 8h1v2H5zm4 0h1v2H9zm-3 3h3v1H6z"/>
  </>,
};

/** Display a decorative icon by name, leaving unknown names empty. */
export function PixelIcon({ name }) {
  return <svg className="pixel-icon" viewBox="0 0 16 16" fill="currentColor" shapeRendering="crispEdges" aria-hidden="true">{icons[name]}</svg>;
}

/** Draw the bowl in integer pixel coordinates so steam, noodles and eyes can move independently. */
export function NoodleBowl() {
  return <svg className="noodle-bowl" viewBox="0 0 64 56" aria-hidden="true" shapeRendering="crispEdges">
    <g className="steam" fill="#fff3db">
      <path d="M15 20v-4h-2v-5h2V8h2v4h-2v3h2v5z"/>
      <path d="M22 16v-3h-2V8h2V5h2v4h-2v3h2v4z"/>
      <path d="M9 23v-2H7v-4h2v3h2v3z"/>
    </g>
    {/* Lifted noodles extend behind the toppings. */}
    <g className="chopsticks">
      <path fill="#b2582e" d="M27 14h4v-1h5v-1h5v-1h5v-1h5V9h5V8h6v3h-6v1h-5v1h-5v1h-5v1h-5v1h-5v1h-4zM26 11h3v-1h3V9h3V8h3V7h3V6h3V5h3V4h3V3h3V2h3V1h3v3h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3z"/>
      <path fill="#ffc089" d="M26 11h3v-1h3V9h3V8h3V7h3V6h3V5h3V4h3V3h3V2h3V1h3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3v1h-3zM27 14h4v-1h5v-1h5v-1h5v-1h5V9h5V8h6v1h-6v1h-5v1h-5v1h-5v1h-5v1h-5v1h-4z"/>
      <path fill="#ec8431" d="M29 11h4v-1h4V9h4v10h1v4h-2v9H28v-9h2v-4h-1z"/>
      <path fill="#ffcb50" d="M29 11h3v7h1v5h-2v8h-3v-8h2v-4h-1zm5-1h3v7h-1v5h1v8h-3v-8h-1v-5h1zm4-1h2v10h1v4h-2v7h-2v-7h2v-4h-1z"/>
      <path fill="#fff0a1" d="M29 11h2v5h-2zm5-1h2v4h-2zm4-1h2v3h-2zm-8 10h2v3h-2zm9 1h1v3h-1z"/>
    </g>
    <path fill="#b94729" d="M5 31v-2h3v-2h6v-2h9v-1h18v1h9v2h6v2h3v2z"/>
    <path fill="#ffb039" d="M6 31v-1h4v-2h6v-1h10v-1h14v1h9v1h4v1h4v2z"/>
    {/* Crispy seaweed, sliced egg, spring onion and chilli oil. */}
    <path fill="#223c37" d="M43 27v-4h1v-5h2v-2h5v1h4v4h-1v3h-1v4z"/>
    <path fill="#50845a" d="M45 23v-4h1v-3h3v1h4v1h-5v2h-1v3zm4-2h2v2h-2z"/>
    <path fill="#f0b977" d="M10 29v-5h2v-3h3v-2h8v2h2v2h2v6z"/>
    <path fill="#fff7da" d="M10 28v-5h2v-3h3v-2h7v1h2v2h2v7z"/>
    <path fill="#ff8928" d="M14 28v-5h2v-1h5v1h1v2h1v3z"/>
    <path fill="#ffd158" d="M14 27v-4h2v-1h4v1h-3v2h-1v2z"/>
    <path fill="#468a40" d="M36 26h3v-2h4v1h4v-2h4v3h2v3h-6v-1h-4v2h-5v-2h-2zM8 28h3v2H8z"/>
    <path fill="#afdb56" d="M36 25h3v2h-3zm4-2h3v2h-3zm6 2h4v2h-4zm5 2h2v2h-2zm-10 0h3v2h-3zM9 26h3v2H9zm14 2h3v2h-3z"/>
    <path fill="#e9542c" d="M28 26h4v2h-4zm4 2h3v2h-3zm20 1h3v2h-3z"/>
    <path fill="#ffe888" d="M13 29h7v1h-7zm12-2h3v1h-3zm10 1h3v1h-3zm9 1h4v1h-4z"/>
    {/* Porcelain rim, red glaze, highlights and pedestal. */}
    <path fill="#251f26" d="M4 30h56v6h-2v4h-2v3h-3v3h-3v2h-4v2h-4v4H22v-4h-4v-2h-4v-2h-3v-3H8v-3H6v-4H4z"/>
    <path fill="#c85237" d="M23 48h18v5H23z"/>
    <path fill="#f58750" d="M24 50h11v2H24z"/>
    <path fill="#e96540" d="M6 33h52v3h-2v4h-2v3h-3v2h-3v2h-5v2H21v-2h-5v-2h-3v-2h-3v-3H8v-4H6z"/>
    <path fill="#ad3b35" d="M49 34h8v4h-2v3h-2v2h-2v2h-3v2h-5v2H26v-1h11v-1h5v-2h3v-2h2v-3h2z"/>
    <path fill="#fee4bd" d="M5 30h54v4H5zM8 35h48v4h-2v3h-3v2h-3v1H16v-1h-3v-2h-3v-3H8z"/>
    <path fill="#fff8df" d="M5 30h42v2H5zm3 5h40v4h-2v3h-3v2H16v-1h-2v-2h-3v-3H8z"/>
    <path fill="#dfa373" d="M48 32h10v2H48zm2 3h6v4h-2v3h-3v2h-3v1h-5v-1h3v-2h2v-3h2z"/>
    <path fill="#ff916c" d="M17 40h5v2h-5zm25 0h5v2h-5z"/>
    <g fill="#36232c">
      <path className="eyes" d="M22 37h3v4h-3zm17 0h3v4h-3z"/>
      <path className="happy-eyes" d="M20 39h2v-2h3v2h2v2h-2v-2h-3v2h-2zm17 0h2v-2h3v2h2v2h-2v-2h-3v2h-2z"/>
      <path d="M29 40h2v1h2v-1h2v2h-2v1h-2v-1h-2z"/>
    </g>
  </svg>;
}
