const repeat = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join("");
function machine(id, total, print, active, fresh, labels = []) {
  const n = Math.min(total, 5);
  const metal = `url(#rail${id})`,
    yellow = `url(#body${id})`;
  let scale = n > 3 ? 0.65 : n > 2 ? 0.82 : 1;
  return `<svg aria-hidden="true" viewBox="0 0 600 238">
<defs>
<linearGradient id="rail${id}" x2="0" y2="100%"><stop stop-color="#919da6"/><stop offset=".18" stop-color="#58616b"/><stop offset=".91" stop-color="#303842"/><stop offset="1" stop-color="#161b20"/></linearGradient>
<radialGradient id="body${id}" cx=".34" cy=".2" r=".79"><stop stop-color="#fff382"/><stop offset=".58" stop-color="#ffce20"/><stop offset=".86" stop-color="#f8a60b"/><stop offset="1" stop-color="#c47506"/></radialGradient>
<pattern id="grid${id}" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="#8593a1" opacity=".17"/></pattern>
<pattern id="stripe${id}" width="22" height="24" patternTransform="skewX(-32)" patternUnits="userSpaceOnUse"><rect width="11" height="24" fill="#edbd32"/></pattern>
</defs>
<rect width="600" height="238" fill="url(#grid${id})"/>
<g fill="none" stroke="#798692" stroke-width="2" opacity=".68"><path d="M17 28v-11h11m544 0h11v11M17 210v11h11m544 0h11v-11"/></g>
<g fill="${metal}"><path d="M52 0h92v112H52z"/><rect x="36" y="-8" width="124" height="80" rx="8" stroke="#11181d" stroke-width="4"/><path d="M39 79h118l-15 33H54Z" stroke="#161c22" stroke-width="3"/><rect x="55" y="106" width="86" height="9" rx="3"/></g>
<rect x="48" y="9" width="100" height="36" rx="4" fill="#22282f" stroke="#75808a"/>
<circle cx="64" cy="27" r="5" fill="${active ? "#ff8b67" : "#75e7ba"}"/><text x="79" y="32" fill="#ecf1f3" font-family="monospace" font-size="14">${print ? "PRINT" : "FEED"}</text>
<rect x="39" y="52" width="118" height="14" fill="#17191c"/><rect x="39" y="52" width="118" height="14" fill="url(#stripe${id})"/>
<path d="M67 117v48M129 117v48" stroke="#99a9b5" stroke-dasharray="4 5" opacity=".6"/>
<rect x="-8" y="169" width="616" height="42" rx="10" fill="#11161a" stroke="#707d84" stroke-width="3"/>
<path d="M0 164h600" stroke="#adb6be" stroke-width="3"/>
${repeat(17, (i) => `<g transform="translate(${8 + i * 37} 190)"><circle r="15" fill="${metal}"/><circle r="9" stroke="#151b20" fill="#313942"/><circle r="4" fill="#86929c"/></g>`)}
<path d="M57 213h72v25H57zm410 0h72v25h-72z" fill="#11161b"/>
<path d="M0 217h600" stroke="#47515c" stroke-width="3"/>
<g font-family="monospace" text-anchor="end"><text x="565" y="36" font-size="13" fill="#c6d1da" letter-spacing="2">${print ? "JOBS" : "EFFECTS"}</text><text x="567" y="83" font-size="46" font-weight="bold" fill="#fff">${String(total).padStart(2, "0")}</text></g>
${repeat(
  n,
  (
    i,
  ) => `<g transform="translate(${305 + (i - (n - 1) / 2) * 139 * scale} 165) scale(${scale})"><g style="--feed:${(98 - 305 + ((n - 1) / 2) * 139 * scale) / scale}px" class="${fresh && i === 0 ? "arrive" : ""}">
<ellipse cy="-2" rx="61" ry="5" fill="#101214" opacity=".65"/>
${
  print
    ? `<path d="M-50 -86H30L50 -65V-1H-50Z" fill="#e1e7ed"/><path d="M30 -86V-65H50" fill="#929fae"/><text x="-36" y="-49" font-family="monospace" font-size="16" font-weight="bold">#${labels[i] ?? 481}</text>${repeat(18, (j) => `<rect x="${-35 + j * 4}" y="-33" height="22" width="${1 + (j % 3)}"/>`)}`
    : `
<path d="M-60 -61Q-39 -42 -10 -60C-28 -92 -7 -115 15 -115C42 -115 54 -82 37 -63C56 -52 60 -27 39 -10C25 3 -23 3 -37 -10Q-59 -23 -60 -61Z" fill="${yellow}" stroke="#c8820a" stroke-width="1.5"/>
<path d="M-41 -48C-21 -44 -12 -61 6 -51C28 -35 5 -11 -17 -19Q-37 -25 -41 -48Z" fill="${yellow}" stroke="#e39508" stroke-width="1.6"/>
<path d="M35 -86Q51 -80 62 -87Q66 -77 51 -74Q60 -74 56 -70Q45 -64 34 -76Z" fill="#ff7728" stroke="#c85713" stroke-width="1.5"/>
<circle cx="23" cy="-93" r="6.4" fill="#242424"/><circle cx="25" cy="-95" r="2" fill="white"/>
<path d="M-7 -99Q0 -109 11 -109M-29 -40Q-20 -41 -16 -44" stroke="#fff8b4" stroke-linecap="round" stroke-width="4" fill="none" opacity=".8"/>
${labels.length ? `<rect x="-32" y="-49" width="56" height="24" rx="4" fill="#fafbff" stroke="#d69414"/><text x="-4" y="-31" text-anchor="middle" fill="#121619" font-family="monospace" font-size="${labels[i] > 999 ? 14 : 19}" font-weight="bold">${labels[i]}</text>` : ""}`
}
</g></g>`,
)}
</svg>`;
}
