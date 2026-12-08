import { useId } from "react";

export function Logo({ size = 28, title = "Peersive" }) {
  const id = "pv" + useId().replace(/:/g, "");
  return (
    <svg width={size} height={size} viewBox="0 0 128 128" role="img" aria-label={title}>
  <defs>
    <linearGradient id={id} x1="14" y1="8" x2="114" y2="122" gradientUnits="userSpaceOnUse"><stop offset="0" stopColor="#4f46e5"/><stop offset="1" stopColor="#0f9fa3"/></linearGradient>
  </defs>
  <path d="M64 7 111 22.5V62c0 28-19 48-47 59C36 110 17 90 17 62V22.5z" fill={`url(#${id})`}/>
  <g transform="translate(-3 4)">
  <path d="M89.6 56.4A27 27 0 1 1 72.3 37.3" fill="none" stroke="#fff" strokeWidth="9" strokeLinecap="round"/>
  <path d="M64 63V50.5M64 63l8 5" fill="none" stroke="#fff" strokeWidth="6" strokeLinecap="round" strokeOpacity=".85"/>
  <path d="M79 47C77 31 88 20.5 106 21c1.5 18-9 29-27 26z" fill="#fff"/>
  <path d="M82 43.5C88 36 94 31 100 27.5" fill="none" stroke="#2f7fa8" strokeWidth="2.4" strokeLinecap="round" strokeOpacity=".55"/>
  </g>
</svg>
  );
}
