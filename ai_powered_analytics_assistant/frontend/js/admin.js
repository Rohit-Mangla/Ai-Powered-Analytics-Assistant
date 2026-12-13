const out = document.querySelector("#out"), message = document.querySelector("#message");
async function get(path) {
  const r = await fetch("/api/v1/admin/" + path, {headers: {"X-Admin-Key": document.querySelector("#key").value}});
  if (!r.ok) throw new Error(`Request failed (${r.status})`);
  return r;
}
async function save(path, name) {
  try {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await (await get(path)).blob()); a.download = name; a.click();
  } catch (e) { message.textContent = e.message; }
}
function cell(row, value, tag = "td") { const c = row.insertCell(); c.textContent = value ?? ""; return c; }
function section(title, rows, download) {
  const box = document.createElement("section"); box.className = "panel"; box.style.overflowX = "auto";
  const h = document.createElement("h2"); h.textContent = `${title} (${rows.length})`; box.append(h);
  if (rows.length) {
    const t = document.createElement("table"); t.cellPadding = 6;
    const head = t.insertRow(); Object.keys(rows[0]).forEach(k => cell(head, k).style.fontWeight = "bold");
    rows.forEach(x => {
      const tr = t.insertRow(); Object.values(x).forEach(v => cell(tr, v));
      if (download && x.available !== false) {
        const b = document.createElement("button"); b.textContent = "Download"; b.onclick = () => download(x);
        tr.insertCell().append(b);
      }
    });
    box.append(t);
  }
  out.append(box);
}
document.querySelector("#load").onclick = async () => {
  out.replaceChildren(); message.textContent = "Loading...";
  try {
    const d = await (await get("summary")).json(); message.textContent = "";
    section("Users", d.users); section("Shared locations", d.locations); section("Recent logins (UTC)", d.logins);
    section("Datasets", d.datasets, x => save(`datasets/${x.id}`, x.file));
    section("Reports", d.reports, x => save(`reports/${x.file}`, x.file));
  } catch (e) { message.textContent = e.message; }
};
