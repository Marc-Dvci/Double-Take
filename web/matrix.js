const pick = document.getElementById("pick");
fetch("/matrix.json")
  .then((r) => r.json())
  .then(({ trials }) => {
    function draw() {
      document.getElementById("grids").innerHTML = ["last", "keyed"]
        .map((mode, j) => {
          const rows = trials
            .map((t, i) => ({ ...t, i }))
            .filter((t) => t.plan.fixture === pick.value && t.policy === mode);
          const bad = rows.filter((t) => t.issues.length).length;
          const header = `<table><caption>${j ? "Full key history" : "Last ID only"}<span class="${bad ? "bad" : "ok"}">${bad} / ${rows.length} failed</span></caption><thead><tr><th>Order</th>${rows
            .slice(0, 4)
            .map(
              (t) =>
                `<th scope="col">A ${t.plan.commands.find((c) => c[0] === 481)[2]}<br>B ${t.plan.commands.find((c) => c[0] === 482)[2]}</th>`,
            )
            .join("")}</tr></thead><tbody>`;
          return (
            header +
            Array.from({ length: 6 }, (_, i) => {
              const line = rows.slice(4 * i, 4 * i + 4);
              const order = line[0].plan.commands
                .map((c) => (c[0] === 481 ? "A" : "B"))
                .join("");
              return `<tr><th scope="row">${order}</th>${line.map((t) => `<td><a href="/lab?trial=${t.i}" class="${t.issues.length ? "fail" : ""}" aria-label="${order}, ${t.effects} effects, load trial ${t.i + 1}">${t.effects}</a></td>`).join("")}</tr>`;
            }).join("") +
            "</tbody></table>"
          );
        })
        .join("");
    }
    pick.onchange = draw;
    draw();
  })
  .catch(
    () =>
      (document.getElementById("grids").textContent =
        "The QNX recording could not be loaded."),
  );
