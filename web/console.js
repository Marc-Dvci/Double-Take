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
let selected = [],
  step = 0,
  timer = null,
  frames = [],
  last = [];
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
