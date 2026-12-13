"use strict";
const $ = (id) => document.getElementById(id);
const modes = {
  blind: "Blind retry",
  last: "Last ID only",
  keyed: "Full key history",
};
const examples = [
  [
    "duck",
    "last",
    "keyed",
    [
      [481, 1, "after"],
      [482, 7, "none"],
      [481, 1, "none"],
    ],
  ],
  [
    "print",
    "blind",
    "keyed",
    [
      [971, 25, "before"],
      [971, 25, "after"],
      [455, 8, "none"],
      [971, 25, "none"],
      [455, 9, "none"],
    ],
  ],
  [
    "duck",
    "blind",
    "keyed",
    [
      [913, 22, "after"],
      [913, 22, "none"],
    ],
  ],
  [
    "print",
    "blind",
    "keyed",
    [
      [72, 5, "none"],
      [73, 10, "none"],
    ],
  ],
];
for (const id of ["left", "right"])
  for (const [k, v] of Object.entries(modes)) $(id).add(new Option(v, k));
let report = null,
  ready = false,
  busy = false;
function plan() {
  return {
    fixture: $("device").value,
    left: $("left").value,
    right: $("right").value,
    commands: [...$("items").children].map((el) => [
      +el.children[0].value,
      +el.children[1].value,
      el.children[2].value,
    ]),
  };
}
function update() {
  const p = plan();
  report = null;
  $("run").disabled = busy || !ready || p.left === p.right;
  $("progress").textContent =
    p.left === p.right ? "Choose two different policies." : "";
  $("append").disabled = p.commands.length >= 24;
  $("dump").disabled = true;
  $("transport").hidden = $("details").hidden = true;
  $("ledger").replaceChildren();
  $("machines").innerHTML = [0, 1]
    .map(
      (i) =>
        `<div class="machine">${machine(i, 0, p.fixture === "print", false, false)}</div>`,
    )
    .join("");
  $("note").textContent =
    "Run the same requests on two fresh devices. Each device keeps its history across service restarts.";
  [...$("items").children].forEach((el, i) => {
    el.lastChild.disabled = p.commands.length === 1;
    [...el.children].forEach((e, j) =>
      e.setAttribute(
        "aria-label",
        ["Order ID", "Payload", "Crash point", "Remove command"][j] +
          " " +
          (i + 1),
      ),
    );
  });
}
function change() {
  $("preset").selectedIndex = 5;
  update();
}
function add([id, payload, cut]) {
  const el = document.createElement("div");
  el.className = "entry";
  el.innerHTML =
    '<input type="number" min="1" max="999999" required><input type="number" min="1" max="999999" required><select><option value="none">None</option><option value="before">Before</option><option value="after">After</option></select><button>×</button>';
  el.children[0].value = id;
  el.children[1].value = payload;
  el.children[2].value = cut;
  el.lastChild.onclick = () => {
    el.remove();
    change();
  };
  el.oninput = change;
  $("items").append(el);
}
function fill([f, a, b, c]) {
  $("device").value = f;
  $("left").value = a;
  $("right").value = b;
  $("items").replaceChildren();
  c.forEach(add);
  update();
}
function random() {
  const number = () => 1 + Math.floor(Math.random() * 9999);
  const ids = [...new Set(Array.from({ length: 5 }, number))];
  const rows = ids.map((k, i) => [
    k,
    i + 1,
    ["before", "after", "none"][Math.floor(Math.random() * 3)],
  ]);
  const pending = rows
    .filter((r) => r[2] !== "none")
    .reverse()
    .map(([k, p]) => [k, p, "none"]);
  $("preset").selectedIndex = 4;
  fill([$("device").value, "last", "keyed", [...rows, ...pending]]);
}
$("preset").onchange = () => {
  const i = $("preset").selectedIndex;
  if (i === 4) random();
  else fill(examples[i]);
};
$("shuffle").onclick = random;
$("append").onclick = () => {
  add(plan().commands.at(-1));
  change();
};
for (const k of ["device", "left", "right"]) $(k).onchange = change;
function download(name, data) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
$("dump").onclick = () => download("comparison.json", report);
$("savePlan").onclick = () => {
  if (valid()) download("plan.json", plan());
};
$("load").onclick = () => $("upload").click();
$("upload").onchange = async (e) => {
  try {
    const file = e.target.files[0];
    if (file.size > 4096) throw Error();
    const { fixture, left, right, commands } = JSON.parse(await file.text());
    if (
      !["duck", "print"].includes(fixture) ||
      ![left, right].every((k) => Object.keys(modes).includes(k)) ||
      left === right ||
      !Array.isArray(commands) ||
      !commands.length ||
      commands.length > 24 ||
      commands.some(
        (r) =>
          !Array.isArray(r) ||
          r.length !== 3 ||
          !r
            .slice(0, 2)
            .every((x) => Number.isInteger(x) && x > 0 && x <= 999999) ||
          !["before", "after", "none"].includes(r[2]),
      )
    )
      throw Error();
    fill([fixture, left, right, commands]);
    change();
  } catch {
    $("progress").textContent = "Invalid plan. Import a saved command stream.";
  } finally {
    e.target.value = "";
  }
};
function draw(n) {
  const { plan: p, runs } = report;
  const total = p.commands.length;
  $("index").max = total;
  $("index").value = n;
  $("at").textContent = n + " / " + total;
  $("back").disabled = n === 1;
  $("forward").disabled = n === total;
  $("machines").innerHTML = runs
    .map((r, i) => {
      const ids = [];
      r.records.slice(0, n).forEach((v, j) => {
        if (v.count > v.before) ids.unshift(p.commands[j][0]);
      });
      const problems = r.issues.filter((v) =>
        v.step ? v.step <= n : n === total,
      );
      return `<div><div class="machine">${machine(i, ids.length, p.fixture === "print", false, false, ids)}</div><div class="reading">${ids.length} effect${ids.length === 1 ? "" : "s"}${ids.length > 5 ? " · last 5 shown" : ""} <b class="${problems.length ? "bad" : "ok"}">${problems.length ? problems[0].kind : n === total ? "Pass" : "In progress"}</b></div></div>`;
    })
    .join("");
  $("note").textContent =
    n < total
      ? "Order #" +
        p.commands[n - 1][0] +
        " · " +
        runs
          .map(
            (r, i) =>
              "AB"[i] +
              ": " +
              r.records[n - 1].status +
              " (" +
              r.records[n - 1].count +
              " recorded)",
          )
          .join(" / ")
      : runs
          .map(
            (r, i) =>
              "AB"[i] +
              " · " +
              (r.issues.map((x) => x.kind + " #" + x.id).join(", ") ||
                "All orders confirmed once"),
          )
          .join("   /   ");
  [...document.querySelectorAll("#ledger button")].forEach((el, j) =>
    el.classList.toggle("active", j + 1 === n),
  );
}
function show() {
  const { plan: p, runs } = report;
  $("transport").hidden = $("details").hidden = false;
  $("dump").disabled = false;
  $("ledger").innerHTML =
    '<div class="labels"><span>Request</span><span>Reply A</span><span>Reply B</span></div>' +
    p.commands
      .map(
        ([id, v, k], j) =>
          `<button><span>#${id} · ${v}<small>${k === "none" ? "No crash" : "Crash " + k}</small></span>${runs
            .map((r) => {
              const x = r.records[j];
              return `<span>${x.status}<small>${x.before} → ${x.count} · PID ${x.worker}</small></span>`;
            })
            .join("")}</button>`,
      )
      .join("");
  [...document.querySelectorAll("#ledger button")].forEach(
    (el, j) => (el.onclick = () => draw(j + 1)),
  );
  $("detailsText").textContent = runs
    .map((r) => r.system + " / " + r.policy + " / " + r.build + "\n" + r.raw)
    .join("\n\n");
  draw(p.commands.length);
}
$("back").onclick = () => draw(+$("index").value - 1);
$("forward").onclick = () => draw(+$("index").value + 1);
$("index").oninput = (e) => draw(+e.target.value);
function valid() {
  return [...$("items").querySelectorAll("input")].every((el) =>
    el.reportValidity(),
  );
}
$("run").onclick = async () => {
  if (!valid() || busy) return;
  busy = true;
  update();
  $("progress").textContent = "Running both policies…";
  const controls = [
    ...document.querySelectorAll(
      ".editor input,.editor button,.editor select,.policies select,.commands button",
    ),
  ].filter((e) => !e.disabled);
  controls.forEach((e) => (e.disabled = true));
  try {
    const res = await fetch("/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(plan()),
    });
    const body = await res.json();
    if (!res.ok) throw Error(body.error);
    report = body;
    show();
    $("progress").textContent =
      "Completed · " + report.plan.commands.length + " commands per policy";
  } catch (e) {
    $("progress").textContent = "Inconclusive. " + e.message;
  } finally {
    busy = false;
    controls.forEach((e) => (e.disabled = false));
    $("run").disabled = false;
  }
};
fill(examples[0]);
fetch("/backend.json")
  .then((r) => r.json())
  .then(async ({ guest }) => {
    const selected = new URLSearchParams(location.search).get("trial");
    if (selected !== null) {
      const { trials } = await (await fetch("/matrix.json")).json();
      const p = trials[Number(selected)]?.plan;
      if (p) {
        fill([p.fixture, p.left, p.right, p.commands]);
        change();
      }
    }
    $("engine").textContent = guest
      ? "Live · QNX 8.0 guest"
      : "Live · Local processes";
    $("description").textContent = guest
      ? "The QNX guest runs your requests. HAM restarts the service after each loss."
      : "Run real worker processes against SQLite or job files on this host. QNX runs are in the inspector.";
    ready = true;
    update();
  })
  .catch(() => {
    $("progress").textContent = "Cannot reach the workbench server.";
  });
