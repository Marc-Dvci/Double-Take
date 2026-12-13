"use strict";
const $ = (id) => document.getElementById(id);
const runs = data.runs;
const fixtures = { duck: "Duck dispenser", print: "Label queue" };
const policies = {
  blind: "Blind retry",
  keyed: "Keyed retry",
  stop: "Stop on loss",
};
const labels = {
  before: "Before effect",
  after: "After effect",
  none: "No crash",
  concurrent: "Concurrent requests",
};
const cutName = (c) =>
  c
    .split("+")
    .map((v) => labels[v])
    .join(" → ");
const fmt = (n) => String(n).padStart(2, "0");
const repeat = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join("");
let selected = [],
  step = 0,
  timer = null,
  frames = [],
  last = [];
function machine(id, n, print, active, fresh) {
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
<g font-family="monospace" text-anchor="end"><text x="565" y="36" font-size="13" fill="#c6d1da" letter-spacing="2">${print ? "JOBS" : "EFFECTS"}</text><text x="567" y="83" font-size="46" font-weight="bold" fill="#fff">${fmt(n)}</text></g>
${repeat(
  n,
  (
    i,
  ) => `<g transform="translate(${305 + (i - (n - 1) / 2) * 139 * scale} 165) scale(${scale})"><g style="--feed:${(98 - 305 + ((n - 1) / 2) * 139 * scale) / scale}px" class="${fresh && i === 0 ? "arrive" : ""}">
<ellipse cy="-2" rx="61" ry="5" fill="#101214" opacity=".65"/>
${
  print
    ? `<path d="M-50 -86H30L50 -65V-1H-50Z" fill="#e1e7ed"/><path d="M30 -86V-65H50" fill="#929fae"/><text x="-36" y="-49" font-family="monospace" font-size="21" font-weight="bold">#481</text>${repeat(18, (j) => `<rect x="${-35 + j * 4}" y="-33" height="22" width="${1 + (j % 3)}"/>`)}`
    : `
<path d="M-60 -61Q-39 -42 -10 -60C-28 -92 -7 -115 15 -115C42 -115 54 -82 37 -63C56 -52 60 -27 39 -10C25 3 -23 3 -37 -10Q-59 -23 -60 -61Z" fill="${yellow}" stroke="#c8820a" stroke-width="1.5"/>
<path d="M-41 -48C-21 -44 -12 -61 6 -51C28 -35 5 -11 -17 -19Q-37 -25 -41 -48Z" fill="${yellow}" stroke="#e39508" stroke-width="1.6"/>
<path d="M35 -86Q51 -80 62 -87Q66 -77 51 -74Q60 -74 56 -70Q45 -64 34 -76Z" fill="#ff7728" stroke="#c85713" stroke-width="1.5"/>
<circle cx="23" cy="-93" r="6.4" fill="#242424"/><circle cx="25" cy="-95" r="2" fill="white"/>
<path d="M-7 -99Q0 -109 11 -109M-29 -40Q-20 -41 -16 -44" stroke="#fff8b4" stroke-linecap="round" stroke-width="4" fill="none" opacity=".8"/>`
}
</g></g>`,
)}
</svg>`;
}
function choices(el, items, value) {
  el.replaceChildren(
    ...items.map(
      ([v, label]) => new Option(label, v, false, String(v) === String(value)),
    ),
  );
}
const match = (r, t) =>
  r.fixture === t.fixture && r.policy === t.policy && r.group === t.group;
function timeline(r) {
  let count = 0,
    status = "Waiting",
    crash = false;
  return r.events.map((e) => {
    let title,
      detail = "";
    switch (e[0]) {
      case "start":
        title = "Client sends #481";
        detail = "PID " + e[2];
        status = "Waiting";
        break;
      case "queued":
        title = "Two senders queued";
        detail = "SEND";
        status = "Queued";
        break;
      case "gate":
        count = Number(e[4]);
        crash = e[5] === "1";
        title = (crash ? "Crash " : "Hold ") + e[2] + " effect";
        detail = "PID " + e[3];
        status = "REPLY";
        break;
      case "result":
        status = e[2] === "0" ? "Success" : "ESRCH";
        title = "Client receives " + status;
        detail = "Try " + e[1];
        break;
      case "restart":
        title = "HAM restarts service";
        detail = "PID " + e[1];
        crash = false;
        break;
      case "conflict":
        title = "Payload change rejected";
        detail = "ID 481";
        break;
      case "end":
        count = r.effects;
        title = "Device count";
        detail = String(count);
        if (r.cut === "concurrent") status = "Submitted";
        break;
    }
    return { count, status, title, detail, crash };
  });
}
function stop() {
  clearInterval(timer);
  timer = null;
  $("play").textContent = "▶ Replay";
}
function seek(to) {
  step = Math.max(0, Math.min(Number($("seek").max), Number(to)));
  $("seek").value = step;
  $("position").textContent =
    fmt(step + 1) + " / " + fmt(1 + Number($("seek").max));
  $("prev").disabled = !step;
  $("next").disabled = step === Number($("seek").max);
  frames.forEach((f, i) => {
    const j = f.indices[Math.min(step, f.indices.length - 1)],
      frame = f[j],
      r = runs[selected[i]];
    const final = j === f.length - 1;
    $("scene" + i).innerHTML = machine(
      i,
      frame.count,
      r.fixture === "print",
      frame.crash,
      last[i] < frame.count,
    );
    last[i] = frame.count;
    $("state" + i).textContent = frame.status;
    $("score" + i).textContent = final ? r.verdict : "Step " + (j + 1);
    $("score" + i).className =
      "verdict " + (final ? (r.verdict === "pass" ? "ok" : "bad") : "yellow");
    $("count" + i).textContent = frame.count + " / 1";
    [...$("events" + i).children].forEach(
      (el, k) =>
        (el.className = "log " + (k === j ? "current" : k > j ? "future" : "")),
    );
  });
  if ($("next").disabled) stop();
}
function render() {
  stop();
  last = [];
  let right = runs[selected.at(-1)];
  const pool = runs.map((r, i) => [r, i]).filter(([r]) => match(r, right));
  choices(
    $("fixture"),
    Object.entries(fixtures).filter(([k]) => runs.some((r) => r.fixture === k)),
    right.fixture,
  );
  choices(
    $("policy"),
    Object.entries(policies).filter(([k]) =>
      runs.some((r) => r.fixture === right.fixture && r.policy === k),
    ),
    right.policy,
  );
  const pair = data.pairs.find(
    ([a, b]) => selected.includes(a) && selected.includes(b),
  );
  const unit = right.fixture === "duck" ? "duck" : "job";
  const left = runs[selected[0]],
    total = Math.max(left.effects, right.effects);
  $("headline").textContent =
    "One order. " +
    ["No", "One", "Two", "Three", "Four", "Five"][total] +
    " " +
    unit +
    (total === 1 ? "" : "s") +
    ".";
  $("subtitle").textContent = pair
    ? "Same client error. Different device counts at failure."
    : "Inspect the client result against the independent device count.";
  $("finding").textContent = pair
    ? `At failure ${pair[2]}, both clients saw ESRCH. Device counts at that point were ${[left, right].map((r, i) => "AB"[i] + " = " + r.events.filter((e) => e[0] === "result")[pair[2] - 1][3]).join(" and ")}.`
    : right.cut === "concurrent"
      ? "Two clients submitted order 481 while the device was blocked. Both requests were queued before release."
      : right.policy === "keyed"
        ? "The device checks the command ID and payload before accepting a retry. The record survives a service restart."
        : "Each trial starts with an empty device. Select a crash schedule to inspect the outcome.";
  frames = selected.map((k) => timeline(runs[k]));
  // Align the matching failure even when one process crossed an extra gate.
  const errors = frames.map((f) =>
    pair ? f.findIndex((e) => e.detail === "Try " + pair[2]) : 0,
  );
  const collision = Math.max(...errors);
  frames.forEach((f, i) => {
    f.indices = f.map((_, j) => j);
    for (let n = errors[i]; n < collision; n++)
      f.indices.splice(n, 0, errors[i] - 1);
  });
  if (pair) {
    const b = document.createElement("button");
    b.id = "compare";
    b.textContent = "Compare at error";
    b.onclick = () => {
      stop();
      seek(collision);
    };
    $("finding").append(b);
  }
  $("lanes").innerHTML = selected
    .map(
      (k, i) =>
        `<div><div class="lanehead"><span class="letter">${"AB"[i]}</span><select id="lane${i}" aria-label="Schedule ${"AB"[i]}"></select><span id="score${i}"></span></div><div class="machine" id="scene${i}"></div><div class="reading"><span>Trial ${fmt(k + 1)}</span><span>Client<strong id="state${i}"></strong></span><span>Count<strong id="count${i}"></strong></span></div></div>`,
    )
    .join("");
  $("history").innerHTML = frames
    .map(
      (f, i) =>
        `<div id="events${i}">${f.map((ev, j) => `<button class="log"><span>${fmt(j + 1)}</span>${ev.title}<span>${ev.detail}</span></button>`).join("")}</div>`,
    )
    .join("");
  selected.forEach((k, i) => {
    const el = $("lane" + i);
    choices(
      el,
      pool.map(([r, j]) => [
        j,
        cutName(r.cut) + (r.group === "main" ? "" : " #" + (j + 1)),
      ]),
      k,
    );
    el.onchange = () => {
      selected[i] = Number(el.value);
      render();
    };
    [...$("events" + i).children].forEach(
      (el, j) =>
        (el.onclick = () => {
          stop();
          seek(frames[i].indices.indexOf(j));
        }),
    );
  });
  $("seek").max = Math.max(...frames.map((f) => f.indices.length)) - 1;
  seek($("seek").max);
  const shorter = data.shorter[selected.at(-1)];
  if (shorter !== null) {
    const b = document.createElement("button");
    b.id = "shorten";
    b.textContent = "Shorten to trial " + (shorter + 1);
    b.onclick = () => openRun(shorter);
    $("finding").append(b);
  }
}
function openRun(k) {
  const pool = runs.map((r, i) => [r, i]).filter(([r]) => match(r, runs[k]));
  const partner = data.pairs.find(([a, b]) => a === k || b === k);
  let other = partner
    ? partner[0] === k
      ? partner[1]
      : partner[0]
    : (pool.find(([r, j]) => j !== k && r.cut === "before")?.[1] ??
      pool.find(([, j]) => j !== k)?.[1]);
  selected = other === undefined ? [k] : [other, k];
  render();
}
function switchTo(f, p) {
  let pool = runs
    .map((r, i) => [r, i])
    .filter(([r]) => r.fixture === f && r.policy === p);
  if (!pool.length)
    pool = runs.map((r, i) => [r, i]).filter(([r]) => r.fixture === f);
  const found = selected.map(
    (k) =>
      pool.find(
        ([r]) => r.cut === runs[k].cut && r.group === runs[k].group,
      )?.[1],
  );
  if (found.every((x) => x !== undefined)) {
    selected = found;
    render();
  } else openRun((pool.find(([r]) => r.cut === "after") ?? pool[0])[1]);
}
$("fixture").onchange = () => switchTo($("fixture").value, $("policy").value);
$("policy").onchange = () => switchTo($("fixture").value, $("policy").value);
$("seek").oninput = (e) => {
  stop();
  seek(e.target.value);
};
$("prev").onclick = () => {
  stop();
  seek(step - 1);
};
$("next").onclick = () => {
  stop();
  seek(step + 1);
};
$("play").onclick = () => {
  if (timer) {
    stop();
    return;
  }
  if ($("next").disabled) seek(0);
  $("play").textContent = "Ⅱ Pause";
  timer = setInterval(() => seek(step + 1), 850);
};
$("raw").onclick = () => {
  stop();
  $("trace").textContent =
    data.system +
    "\n" +
    data.build +
    "\n\n" +
    selected
      .map((k) => {
        const r = runs[k];
        return `Trial ${k + 1}   ${r.group}\n/tmp/dt ${r.fixture} ${r.policy} ${r.cut}\n${r.events.map((e) => e.join(" ")).join("\n")}`;
      })
      .join("\n\n");
  $("dialog").showModal();
};
$("close").onclick = () => $("dialog").close();
$("save").onclick = () => {
  const a = document.createElement("a");
  a.download = "doubletake.json";
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$("summary").textContent =
  `All ${runs.length} trials · ${runs.filter((r) => r.verdict !== "pass").length} violations`;
$("runs").innerHTML = runs
  .map(
    (r, i) =>
      `<button class="pick"><span>${fmt(i + 1)}</span>${r.group} / ${r.fixture} / ${r.policy} / ${r.cut}<b class="${r.verdict === "pass" ? "ok" : "bad"}">${r.verdict}</b></button>`,
  )
  .join("");
[...$("runs").children].forEach(
  (b, i) =>
    (b.onclick = () => {
      openRun(i);
      $("catalog").open = false;
      window.scrollTo(0, 0);
    }),
);
$("source").textContent =
  "● Recorded  /  " + data.system.split(" ").slice(0, 2).join(" ");
$("footer").textContent =
  "Recorded device simulation · " + data.system + " · cksum " + data.build;
openRun(
  Math.max(
    0,
    runs.findIndex((r) => r.cut === "after" && r.policy === "blind"),
  ),
);
