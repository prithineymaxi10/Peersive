import { animalDataUrl } from "./pixel/sprites.js";
const dark = "#2b2b33";

export const ART = {
  rabbit: () => (<>
    <ellipse cx="32" cy="46" rx="17" ry="13" fill="#ece5da" /><circle cx="49" cy="51" r="5" fill="#fff" />
    <ellipse cx="25" cy="14" rx="4.6" ry="12" fill="#ece5da" transform="rotate(-10 25 14)" /><ellipse cx="39" cy="14" rx="4.6" ry="12" fill="#ece5da" transform="rotate(10 39 14)" />
    <ellipse cx="25" cy="15" rx="2.2" ry="8" fill="#f4b6c0" transform="rotate(-10 25 15)" /><ellipse cx="39" cy="15" rx="2.2" ry="8" fill="#f4b6c0" transform="rotate(10 39 15)" />
    <circle cx="32" cy="32" r="12" fill="#f5efe6" />
    <circle cx="27.5" cy="30" r="1.8" fill={dark} /><circle cx="36.5" cy="30" r="1.8" fill={dark} />
    <ellipse cx="32" cy="35" rx="2.2" ry="1.6" fill="#f08da0" />
    <path d="M32 36.6v2.4M32 39q-2.4 2-4 .6M32 39q2.4 2 4 .6" stroke="#b88" fill="none" strokeWidth="1" strokeLinecap="round" />
    <ellipse cx="25" cy="58" rx="5" ry="2.6" fill="#ddd3c4" /><ellipse cx="39" cy="58" rx="5" ry="2.6" fill="#ddd3c4" />
  </>),
  bee: () => (<>
    <clipPath id="beeclip"><ellipse cx="32" cy="42" rx="13" ry="12" /></clipPath>
    <ellipse cx="20" cy="26" rx="11" ry="6.5" fill="#cfe6ff" opacity=".85" transform="rotate(-28 20 26)" /><ellipse cx="44" cy="26" rx="11" ry="6.5" fill="#cfe6ff" opacity=".85" transform="rotate(28 44 26)" />
    <ellipse cx="32" cy="42" rx="13" ry="12" fill="#f7c331" />
    <g clipPath="url(#beeclip)" stroke={dark} strokeWidth="4.4"><path d="M16 38h32M16 47h32" /></g>
    <path d="M32 53l-2.4 5.4h4.8z" fill={dark} />
    <circle cx="32" cy="27" r="8.5" fill="#3a3340" /><circle cx="28.4" cy="26" r="2.6" fill="#fff" /><circle cx="35.6" cy="26" r="2.6" fill="#fff" />
    <circle cx="28.6" cy="26.4" r="1.2" fill={dark} /><circle cx="35.4" cy="26.4" r="1.2" fill={dark} />
    <path d="M29 20q-3-6-6-7M35 20q3-6 6-7" stroke={dark} strokeWidth="1.5" fill="none" strokeLinecap="round" />
    <path d="M29.5 30.5q2.5 2 5 0" stroke="#f7c331" strokeWidth="1.4" fill="none" strokeLinecap="round" />
  </>),
  frog: () => (<>
    <ellipse cx="14" cy="55" rx="9" ry="3.6" fill="#4aa64a" /><ellipse cx="50" cy="55" rx="9" ry="3.6" fill="#4aa64a" />
    <ellipse cx="32" cy="42" rx="22" ry="15" fill="#5cb85c" /><ellipse cx="32" cy="47" rx="14" ry="9" fill="#b3e594" />
    <circle cx="21" cy="26" r="8" fill="#5cb85c" /><circle cx="43" cy="26" r="8" fill="#5cb85c" />
    <circle cx="21" cy="25" r="5.2" fill="#fff" /><circle cx="43" cy="25" r="5.2" fill="#fff" />
    <circle cx="21.6" cy="25.6" r="2.7" fill="#1f2a2f" /><circle cx="42.4" cy="25.6" r="2.7" fill="#1f2a2f" />
    <path d="M17 42q15 9 30 0" stroke="#2f7a3a" strokeWidth="2" fill="none" strokeLinecap="round" />
    <circle cx="29" cy="36" r="1" fill="#2f7a3a" /><circle cx="35" cy="36" r="1" fill="#2f7a3a" />
    <circle cx="22" cy="40" r="2" fill="#4aa64a" opacity=".6" /><circle cx="44" cy="39" r="2.4" fill="#4aa64a" opacity=".6" />
  </>),
  butterfly: () => (<g stroke="#3a2418" strokeWidth="1.6" strokeLinejoin="round">
    <path d="M32 30C16 8 3 13 7 28c2 8 15 10 25 6z" fill="#f08a24" /><path d="M32 30C48 8 61 13 57 28c-2 8-15 10-25 6z" fill="#f08a24" />
    <path d="M32 36C19 38 9 46 15 55c6 5 15-3 17-15z" fill="#f6ad52" /><path d="M32 36c13 2 23 10 17 19-6 5-15-3-17-15z" fill="#f6ad52" />
    <g stroke="none" fill="#fff"><circle cx="13" cy="23" r="2.1" /><circle cx="19" cy="17" r="1.6" /><circle cx="51" cy="23" r="2.1" /><circle cx="45" cy="17" r="1.6" /><circle cx="17" cy="49" r="1.6" /><circle cx="47" cy="49" r="1.6" /></g>
    <rect x="30.4" y="25" width="3.2" height="24" rx="1.6" fill="#3a2418" stroke="none" />
    <path d="M31 26q-4-8-9-10M33 26q4-8 9-10" fill="none" strokeWidth="1.4" strokeLinecap="round" />
  </g>),
  hummingbird: () => (<>
    <path d="M3 24l19 5" stroke={dark} strokeWidth="2" strokeLinecap="round" />
    <path d="M44 36L62 52l-12-5z" fill="#157a65" /><path d="M42 38L56 56l-6-12z" fill="#1b8f77" />
    <ellipse cx="33" cy="35" rx="15" ry="9.5" fill="#1fa98a" transform="rotate(-14 33 35)" /><circle cx="24" cy="29" r="7.4" fill="#22b595" />
    <ellipse cx="25" cy="34" rx="4.8" ry="3.2" fill="#d6304a" transform="rotate(-10 25 34)" />
    <ellipse cx="34" cy="42" rx="9" ry="4" fill="#e9f4ee" transform="rotate(-14 34 42)" opacity=".85" />
    <circle cx="22.4" cy="27.6" r="1.5" fill="#111" />
    <path d="M31 30C32 12 46 5 54 10 48 18 42 28 35 35z" fill="#9be8d4" opacity=".9" />
    <path d="M31 31C26 16 14 10 8 14c7 4 13 12 18 22z" fill="#9be8d4" opacity=".55" />
  </>),
  deer: () => (<>
    <path d="M24 50Q20 60 18 64h28Q44 60 40 50z" fill="#b5804f" />
    <path d="M23 24 17 8M17 8 10 5M19 15l-8 .5M41 24l6-16M47 8l7-3M45 15l8 .5" stroke="#7a5230" strokeWidth="2.6" strokeLinecap="round" fill="none" />
    <ellipse cx="16" cy="28" rx="7" ry="3.8" fill="#b98557" transform="rotate(-28 16 28)" /><ellipse cx="48" cy="28" rx="7" ry="3.8" fill="#b98557" transform="rotate(28 48 28)" />
    <path d="M20 25Q32 18 44 25Q42 45 36 55Q32 59 28 55Q22 45 20 25z" fill="#cc9763" />
    <ellipse cx="32" cy="50" rx="6.6" ry="5" fill="#f2dfc4" /><ellipse cx="32" cy="53" rx="2.6" ry="1.8" fill="#3a2a22" />
    <circle cx="25.5" cy="35" r="2.1" fill={dark} /><circle cx="38.5" cy="35" r="2.1" fill={dark} />
    <circle cx="26" cy="34.4" r=".7" fill="#fff" /><circle cx="39" cy="34.4" r=".7" fill="#fff" />
    <g fill="#f2dfc4" opacity=".75"><circle cx="29" cy="28" r="1.2" /><circle cx="35" cy="28" r="1.2" /><circle cx="32" cy="31" r="1" /></g>
  </>),
  squirrel: () => (<>
    <path d="M22 50C2 52-2 24 13 11c3 10 11 14 16 24z" fill="#c4682a" /><path d="M20 44C8 44 5 28 14 18c2 7 8 11 12 18z" fill="#e0925a" opacity=".6" />
    <ellipse cx="33" cy="45" rx="12" ry="14" fill="#d97a35" /><ellipse cx="37" cy="49" rx="6" ry="9" fill="#f5dec2" />
    <circle cx="41" cy="27" r="9.2" fill="#d97a35" /><path d="M35 21l-1-9 8 6z" fill="#b5601f" /><path d="M36 19l-.6-4.4 4 3z" fill="#f0b48a" />
    <circle cx="44" cy="26" r="1.7" fill="#111" /><circle cx="44.5" cy="25.5" r=".6" fill="#fff" /><circle cx="49.6" cy="29.6" r="1.5" fill={dark} />
    <ellipse cx="45" cy="43" rx="4.2" ry="4.8" fill="#b2793a" /><path d="M40.6 41.4q4.4-5.4 8.8 0z" fill="#6b4423" /><circle cx="41" cy="43" r="2.4" fill="#d97a35" />
    <ellipse cx="35" cy="58.5" rx="8" ry="2.8" fill="#b5601f" />
  </>),
  fox: () => (<>
    <path d="M9 24 17 4l11 14q4-1 8 0L47 4l8 20q0 22-23 33Q9 46 9 24z" fill="#e8772e" />
    <path d="M13 22l4-12 7 8zM51 22l-4-12-7 8z" fill="#3b2a22" opacity=".85" />
    <path d="M13 33q19 8 38 0Q47 50 32 57 17 50 13 33z" fill="#fff7ee" />
    <ellipse cx="22.5" cy="31" rx="2.5" ry="2.8" fill={dark} /><ellipse cx="41.5" cy="31" rx="2.5" ry="2.8" fill={dark} />
    <circle cx="23.2" cy="30.2" r=".8" fill="#fff" /><circle cx="42.2" cy="30.2" r=".8" fill="#fff" />
    <ellipse cx="32" cy="50.6" rx="3.6" ry="2.8" fill="#1f1a1a" />
    <path d="M32 53q-2 3-5 2M32 53q2 3 5 2" stroke="#6b4a3a" fill="none" strokeWidth="1.1" strokeLinecap="round" />
  </>),
  owl: () => (<>
    <ellipse cx="32" cy="38" rx="19" ry="21" fill="#8b6a4a" />
    <path d="M15 24 13 7l13 9zM49 24l2-17-13 9z" fill="#6f523a" />
    <ellipse cx="32" cy="46" rx="11.5" ry="12" fill="#ebdcc2" />
    <path d="M25 44q2 2 4 0M33 44q2 2 4 0M29 51q3 2 6 0M25 55q2 2 4 0M35 55q2 2 4 0" stroke="#b89a76" fill="none" strokeWidth="1.3" strokeLinecap="round" />
    <circle cx="23.5" cy="29" r="8.8" fill="#f6efe2" /><circle cx="40.5" cy="29" r="8.8" fill="#f6efe2" />
    <circle cx="23.5" cy="29" r="5.2" fill="#f2b632" /><circle cx="40.5" cy="29" r="5.2" fill="#f2b632" />
    <circle cx="23.5" cy="29" r="2.7" fill="#1b1b22" /><circle cx="40.5" cy="29" r="2.7" fill="#1b1b22" />
    <circle cx="24.4" cy="28" r=".9" fill="#fff" /><circle cx="41.4" cy="28" r=".9" fill="#fff" />
    <path d="M32 31l-3.6 7 3.6 4 3.6-4z" fill="#e58a2e" />
    <path d="M24 58l-2 5M27 58v5M30 58l2 5M34 58l-2 5M37 58v5M40 58l2 5" stroke="#e58a2e" strokeWidth="1.8" strokeLinecap="round" />
  </>),
  koi: () => (<>
    <path d="M32 46C21 51 19 60 24 63c4-2 8-6 8-6s4 4 8 6c5-3 3-12-8-17z" fill="#f4a261" opacity=".9" />
    <ellipse cx="18" cy="30" rx="7" ry="3.2" fill="#f4a261" transform="rotate(-38 18 30)" /><ellipse cx="46" cy="30" rx="7" ry="3.2" fill="#f4a261" transform="rotate(38 46 30)" />
    <path d="M32 3C45 8 47 28 43 41c-2 8-6 10-11 10s-9-2-11-10C17 28 19 8 32 3z" fill="#fff4ea" stroke="#f1d7bf" />
    <path d="M32 5c9 3 11 12 5 16-6 3-11-6-5-16z" fill="#e8552b" /><ellipse cx="34" cy="34" rx="6.5" ry="8" fill="#f08a3c" /><circle cx="26" cy="22" r="3" fill="#e8552b" opacity=".9" />
    <circle cx="26.5" cy="12" r="1.6" fill="#222" /><circle cx="37.5" cy="12" r="1.6" fill="#222" />
  </>),
  bear: () => (<>
    <circle cx="14" cy="16" r="8" fill="#7a4e2c" /><circle cx="50" cy="16" r="8" fill="#7a4e2c" /><circle cx="14" cy="16" r="3.8" fill="#c89a72" /><circle cx="50" cy="16" r="3.8" fill="#c89a72" />
    <circle cx="32" cy="35" r="22" fill="#8f5a33" />
    <ellipse cx="32" cy="44" rx="11" ry="9" fill="#dbb78d" /><ellipse cx="32" cy="40" rx="4.2" ry="3.1" fill="#2b2118" />
    <path d="M32 43v4M32 47q-3 2.8-5.6.6M32 47q3 2.8 5.6.6" stroke="#2b2118" strokeWidth="1.4" fill="none" strokeLinecap="round" />
    <circle cx="23" cy="30" r="2.3" fill="#1b1b22" /><circle cx="41" cy="30" r="2.3" fill="#1b1b22" /><circle cx="23.7" cy="29.3" r=".8" fill="#fff" /><circle cx="41.7" cy="29.3" r=".8" fill="#fff" />
  </>),
  eagle: () => (<>
    <g fill="#6b4a2c"><path d="M30 26C21 13 8 10 0 18c6 1 12 5 14 11-6 0-11 4-13 10 10-3 18-1 24 5l5-5z" />
      <path d="M34 26c9-13 22-16 30-8-6 1-12 5-14 11 6 0 11 4 13 10-10-3-18-1-24 5l-5-5z" /></g>
    <path d="M12 24q8 0 14 8M52 24q-8 0-14 8" stroke="#8c6a45" strokeWidth="1.6" fill="none" strokeLinecap="round" />
    <path d="M26 50l-3 12 9-4 9 4-3-12z" fill="#f4efe6" /><ellipse cx="32" cy="38" rx="6.8" ry="16" fill="#7b5636" />
    <circle cx="32" cy="20" r="7.4" fill="#fbf7ef" /><path d="M27.6 21.4q4.4-1.6 8.8 0-.6 6.4-4.4 7.4-3.8-1-4.4-7.4z" fill="#f2b632" />
    <circle cx="29.2" cy="18.6" r="1.4" fill="#111" /><circle cx="34.8" cy="18.6" r="1.4" fill="#111" /><path d="M27 16.6l3 1.2M37 16.6l-3 1.2" stroke="#b58a2b" strokeWidth="1" />
  </>),
  wolf: () => (<>
    <path d="M10 28 12 3l16 13zM54 28 52 3 36 16z" fill="#6d7683" /><path d="M15 22l1-12 7 6zM49 22l-1-12-7 6z" fill="#d0aaaa" />
    <path d="M9 28Q9 13 32 13t23 15Q55 44 41 52l-9 8-9-8Q9 44 9 28z" fill="#8c96a3" />
    <path d="M21 40Q32 33 43 40Q41 52 32 59 23 52 21 40z" fill="#e6eaf0" />
    <path d="M11 30q9 3 14-1l-4-8zM53 30q-9 3-14-1l4-8z" fill="#6d7683" opacity=".55" />
    <ellipse cx="23.5" cy="30" rx="3.2" ry="2.4" fill="#e6b02e" transform="rotate(12 23.5 30)" /><ellipse cx="40.5" cy="30" rx="3.2" ry="2.4" fill="#e6b02e" transform="rotate(-12 40.5 30)" />
    <circle cx="23.8" cy="30.2" r="1.3" fill="#111" /><circle cx="40.2" cy="30.2" r="1.3" fill="#111" />
    <path d="M28 46q4-3.4 8 0l-4 4.4z" fill="#1b1b22" /><path d="M32 51q-1 3-4 3M32 51q1 3 4 3" stroke="#555d69" strokeWidth="1.1" fill="none" strokeLinecap="round" />
  </>),
  ladybug: () => (<>
    <path d="M32 14q-4-8-9-8M32 14q4-8 9-8" stroke={dark} strokeWidth="1.6" fill="none" strokeLinecap="round" />
    <circle cx="32" cy="22" r="8.5" fill={dark} /><circle cx="28.6" cy="21" r="2.3" fill="#fff" /><circle cx="35.4" cy="21" r="2.3" fill="#fff" /><circle cx="28.8" cy="21.3" r="1" fill={dark} /><circle cx="35.2" cy="21.3" r="1" fill={dark} />
    <ellipse cx="32" cy="42" rx="19" ry="18" fill="#e53935" /><path d="M32 25v36" stroke={dark} strokeWidth="2" />
    <g fill={dark}><circle cx="23" cy="36" r="3.4" /><circle cx="41" cy="36" r="3.4" /><circle cx="22" cy="48" r="2.8" /><circle cx="42" cy="48" r="2.8" /><circle cx="32" cy="54" r="0" /></g>
    <ellipse cx="25" cy="31" rx="4" ry="2.4" fill="#fff" opacity=".3" transform="rotate(-30 25 31)" />
  </>),
  dragonfly: () => (<>
    <ellipse cx="17" cy="23" rx="15" ry="5.6" fill="#bfe6ff" opacity=".8" transform="rotate(-12 17 23)" /><ellipse cx="47" cy="23" rx="15" ry="5.6" fill="#bfe6ff" opacity=".8" transform="rotate(12 47 23)" />
    <ellipse cx="19" cy="33" rx="13" ry="4.6" fill="#a9dcff" opacity=".7" transform="rotate(10 19 33)" /><ellipse cx="45" cy="33" rx="13" ry="4.6" fill="#a9dcff" opacity=".7" transform="rotate(-10 45 33)" />
    <rect x="29.4" y="24" width="5.2" height="36" rx="2.6" fill="#1fa7a0" /><g stroke="#0e6f6a" strokeWidth="1.4"><path d="M29.4 40h5.2M29.4 46h5.2M29.4 52h5.2" /></g>
    <circle cx="32" cy="20" r="7.4" fill="#1fa7a0" /><circle cx="28" cy="18.6" r="3.2" fill="#ffd54f" /><circle cx="36" cy="18.6" r="3.2" fill="#ffd54f" /><circle cx="28" cy="18.8" r="1.3" fill={dark} /><circle cx="36" cy="18.8" r="1.3" fill={dark} />
  </>),
  mouse: () => (<>
    <path d="M48 52q14-2 10-16" stroke="#e6a9a9" strokeWidth="2.6" fill="none" strokeLinecap="round" />
    <ellipse cx="32" cy="46" rx="18" ry="13" fill="#b9a089" /><ellipse cx="32" cy="50" rx="11" ry="8" fill="#e9dccb" />
    <circle cx="19" cy="27" r="9" fill="#b9a089" /><circle cx="45" cy="27" r="9" fill="#b9a089" /><circle cx="19" cy="27" r="5.4" fill="#f0b7bd" /><circle cx="45" cy="27" r="5.4" fill="#f0b7bd" />
    <ellipse cx="32" cy="35" rx="13" ry="11.5" fill="#c9b29a" /><circle cx="26.6" cy="33" r="1.8" fill={dark} /><circle cx="37.4" cy="33" r="1.8" fill={dark} /><ellipse cx="32" cy="39" rx="2.4" ry="1.8" fill="#e58a98" />
    <path d="M20 38l-9-1.4M20 40.6l-8 2.4M44 38l9-1.4M44 40.6l8 2.4" stroke="#8a7864" strokeWidth="1" strokeLinecap="round" />
  </>),
  bluebird: () => (<>
    <path d="M10 44l-6 10 12-4z" fill="#2b6cb0" /><ellipse cx="32" cy="40" rx="19" ry="15" fill="#3b82d6" /><ellipse cx="34" cy="46" rx="12" ry="8.6" fill="#f4a261" />
    <path d="M18 34q12-9 24 2q-8 12-20 6z" fill="#2563b0" /><path d="M24 38q8-5 16 1" stroke="#9cc6f5" strokeWidth="1.4" fill="none" />
    <circle cx="44" cy="25" r="11.5" fill="#3b82d6" /><circle cx="47.5" cy="23" r="2.7" fill="#fff" /><circle cx="48" cy="23.2" r="1.3" fill={dark} />
    <path d="M54 26l9 2.6-9 2.8z" fill="#f5b73b" /><path d="M28 54v6M38 54v6" stroke="#7a5c3a" strokeWidth="2" strokeLinecap="round" />
  </>),
  woodpecker: () => (<>
    <path d="M14 30q-4 14 6 28l8-4z" fill="#26262d" /><ellipse cx="30" cy="40" rx="14" ry="19" fill="#26262d" /><ellipse cx="34" cy="42" rx="8" ry="14" fill="#f3ece0" />
    <path d="M18 36h6M17 44h7" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" /><circle cx="36" cy="18" r="11" fill="#26262d" />
    <path d="M26 12q10-9 20 0q-5-2-10 3-5-4-10-3z" fill="#e63946" /><circle cx="39" cy="17" r="2.6" fill="#fff" /><circle cx="39.6" cy="17.2" r="1.2" fill={dark} />
    <path d="M46 20l15 3-15 4z" fill="#7a6a58" /><path d="M32 56v6M38 56v6" stroke="#6a5b4a" strokeWidth="2.2" strokeLinecap="round" />
  </>),
  hedgehog: () => (<>
    <ellipse cx="30" cy="40" rx="24" ry="18" fill="#6b4f3a" />
    <g stroke="#3f2d20" strokeWidth="2.2" strokeLinecap="round"><path d="M10 30l-5-6M16 22l-3-8M24 17l-1-8M33 15l1-8M42 18l3-8M50 25l6-6M54 34l7-3M52 44l8 1" /></g>
    <g stroke="#a98466" strokeWidth="1.2" strokeLinecap="round"><path d="M16 36l8-4M26 31l8-3M36 31l8-1M44 38l7-2" /></g>
    <path d="M40 33q16 0 22 12q-4 7-14 7q-8-2-8-19z" fill="#e8c9a6" /><circle cx="52" cy="40" r="1.9" fill={dark} /><circle cx="62" cy="46" r="2.4" fill={dark} /><path d="M54 45q3 2 5 0" stroke="#a37e5b" strokeWidth="1.2" fill="none" />
    <ellipse cx="22" cy="57" rx="5" ry="2.6" fill="#e8c9a6" /><ellipse cx="40" cy="57" rx="5" ry="2.6" fill="#e8c9a6" />
  </>),
  duck: () => (<>
    <path d="M8 40q4 18 24 18t24-18q-6-10-24-8-16 0-24 8z" fill="#f1ede4" /><path d="M14 44q18 6 36 0" stroke="#d9d2c2" strokeWidth="1.4" fill="none" />
    <path d="M10 36q-6-2-8 4 6 2 12 2z" fill="#9a8b6c" /><circle cx="41" cy="20" r="11.5" fill="#1d8a5e" /><path d="M30.6 26q10 6 21 0" stroke="#fff" strokeWidth="2.2" fill="none" />
    <circle cx="44.4" cy="17.6" r="2.4" fill="#fff" /><circle cx="45" cy="17.8" r="1.2" fill={dark} /><path d="M50 21q10-1 12 3-6 4-12 2z" fill="#f2b632" />
    <path d="M22 38q8-7 16 0" stroke="#8a7a58" strokeWidth="2.4" fill="none" strokeLinecap="round" />
  </>),
  heron: () => (<>
    <path d="M30 34q-4-12 6-20" stroke="#8fa3b8" strokeWidth="6" fill="none" strokeLinecap="round" /><ellipse cx="26" cy="40" rx="15" ry="10" fill="#9fb2c6" />
    <path d="M12 38q-8 6-6 14 9-2 14-10z" fill="#6f8399" /><circle cx="38" cy="12" r="6.4" fill="#eef2f6" /><path d="M32 8q-6-2-9-1 5 3 9 5z" fill={dark} /><circle cx="40" cy="11" r="1.4" fill={dark} />
    <path d="M43 12l17 3-17 4z" fill="#e7a63a" /><path d="M22 49v13M30 49v13" stroke="#c78f3a" strokeWidth="2" strokeLinecap="round" /><path d="M18 62h8M26 62h8" stroke="#c78f3a" strokeWidth="2" strokeLinecap="round" />
    <path d="M20 40q6 4 14-2" stroke="#fff" strokeWidth="1.4" fill="none" opacity=".7" />
  </>),
  turtle: () => (<>
    <ellipse cx="13" cy="50" rx="5" ry="3.4" fill="#78a85a" /><ellipse cx="46" cy="52" rx="5" ry="3.4" fill="#78a85a" /><ellipse cx="22" cy="54" rx="5" ry="3" fill="#78a85a" />
    <path d="M6 48q2-26 26-26t26 26z" fill="#5f8f4a" /><path d="M6 48q2-26 26-26t26 26z" fill="none" stroke="#3f6a30" strokeWidth="2" />
    <g stroke="#3f6a30" strokeWidth="1.8" fill="none"><path d="M32 22v26M18 30l14 8 14-8M12 42l20 6 20-6" /></g>
    <ellipse cx="56" cy="38" rx="7.6" ry="6.2" fill="#8ec36c" /><circle cx="58.6" cy="36" r="1.7" fill={dark} /><path d="M56 41q2.4 1.6 4.6 0" stroke="#3f6a30" strokeWidth="1.2" fill="none" /><path d="M6 48h52" stroke="#3f6a30" strokeWidth="2.4" />
  </>),
  otter: () => (<>
    <path d="M6 52q10 6 22 2" stroke="#6b4a33" strokeWidth="7" fill="none" strokeLinecap="round" />
    <ellipse cx="32" cy="44" rx="17" ry="14" fill="#7a5539" /><ellipse cx="32" cy="48" rx="10" ry="8" fill="#e6cfae" />
    <circle cx="19" cy="20" r="4.6" fill="#7a5539" /><circle cx="45" cy="20" r="4.6" fill="#7a5539" /><ellipse cx="32" cy="29" rx="15" ry="13" fill="#8a6244" />
    <ellipse cx="32" cy="35" rx="9" ry="6.6" fill="#e6cfae" /><circle cx="26" cy="26" r="2" fill={dark} /><circle cx="38" cy="26" r="2" fill={dark} /><ellipse cx="32" cy="31.4" rx="3.2" ry="2.2" fill={dark} />
    <path d="M26 37q6 3 12 0" stroke="#7a5539" strokeWidth="1.2" fill="none" /><path d="M22 34l-8-1M22 36.6l-7 3M42 34l8-1M42 36.6l7 3" stroke="#fff" strokeWidth="1" strokeLinecap="round" />
  </>),
};

export function Animal({ id, size = 64, locked = false, className = "" }) {
  const A = ART[id];
  if (!A) return <img className={`animal px ${locked ? "locked" : ""} ${className}`} alt="" width={size} height={size} src={animalDataUrl(id, locked, 4)} style={{ imageRendering: "pixelated" }} />;
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} className={`animal ${locked ? "locked" : ""} ${className}`} aria-hidden="true">
      {A && <A />}
    </svg>
  );
}

export const FACTS = {
  pony: "A pony can sleep standing up, because its legs lock in place.",
  boar: "Wild boar have an excellent nose and can smell food buried under 20 cm of soil.",
  raccoon: "Raccoon front paws are so sensitive that they can recognise things by touch alone.",
  swan: "Swans are loyal and often keep the same partner for life.",
  beaver: "A beaver's teeth never stop growing, so gnawing wood keeps them the right length.",
  camel: "A camel's hump stores fat, not water, and the fat lets it travel for days without food.",
  fennec: "A fennec fox's huge ears give off heat, which helps it stay cool in the desert.",
  lizard: "Sand lizards lift their feet in turns when the sand is too hot to stand on.",
  stag: "A stag's antlers can grow a centimetre a day, the fastest-growing tissue of any mammal.",
  pheasant: "Pheasants roost in trees at night, even though they spend the day on the ground.",
  badger: "Badgers keep their burrows spotless and change their bedding of dry grass.",
  arctic_fox: "An arctic fox changes from brown to white as the snow arrives.",
  snowy_owl: "Snowy owls hunt in daylight, because the sun hardly sets in their summer.",
  goat: "Mountain goats grip rock with split hooves that act like climbing shoes.",
  firefly: "Fireflies glow with almost no heat, so nearly all their energy becomes light.",
  bat: "Bats find their way in the dark by listening to the echoes of their own calls.",
  seal: "A seal can hold its breath for more than half an hour.",
  crab: "Crabs walk sideways because their legs bend outwards.",
  rabbit: "Rabbits can see almost all the way around them without turning their heads.",
  bee: "A honeybee visits up to 100 flowers on a single trip.",
  frog: "Frogs absorb water through their skin, so they never need to drink.",
  butterfly: "Monarchs migrate thousands of kilometres, using the sun as a compass.",
  hummingbird: "A hummingbird's wings beat about 50 times every second.",
  deer: "Deer shed and regrow their antlers every single year.",
  squirrel: "Squirrels forget where they bury many acorns, which is how oak trees spread.",
  fox: "Foxes use Earth's magnetic field to aim their pounce.",
  owl: "Owls can turn their heads about 270 degrees.",
  koi: "Koi can live for more than 50 years, and some for over 100.",
  bear: "Bears have an excellent sense of smell, far better than a dog's.",
  eagle: "An eagle can spot a rabbit from more than three kilometres away.",
  wolf: "Wolves howl to stay in touch across long distances.",
  ladybug: "A ladybug can eat more than 5,000 aphids in its lifetime, which protects whole gardens.",
  dragonfly: "Dragonflies catch about nine out of ten of the insects they chase, one of the best hunting records of any animal.",
  mouse: "Field mice store seeds for winter, and forgotten caches grow into new plants.",
  bluebird: "Bluebirds are not really blue. Their feathers scatter light, the way the sky does.",
  woodpecker: "A woodpecker's tongue wraps around its skull to cushion its brain while it drums.",
  hedgehog: "A hedgehog has around 5,000 spines, and each one is a hollow hair.",
  duck: "A duck's feathers are so waterproof that its skin can stay dry while it dives.",
  heron: "Herons can stand motionless for an hour, waiting for a fish to wander close.",
  turtle: "Pond turtles bask in the sun to warm up, and breathe through their skin when hibernating.",
  otter: "Otters hold hands while they sleep, so they do not drift apart.",
};
