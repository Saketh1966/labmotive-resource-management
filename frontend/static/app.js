function currentRole() {
  return document.getElementById("role-select").value;
}

async function refresh() {
  const res = await fetch("/api/summary");
  const s = await res.json();
  const sim = s.replay_simulation_100;
  const n0 = sim.unguarded_naive;
  const g1 = sim.guarded_transactional;

  const kpis = [
    ["Physics Benches", s.equipment.length],
    ["Pending Approvals", s.pending_approvals],
    ["Waitlisted Slots", s.waitlisted_count],
    ["Double-Book (Guarded)", `${g1.double_booked_collisions} (vs ${n0.double_booked_collisions})`],
    ["Untrained Blocked", g1.blocked_untrained_attempts],
    ["Waitlist Promoted", g1.waitlist_promotions]
  ];
  document.getElementById("kpis").innerHTML = kpis.map(([l, v]) =>
    `<div class="kpi"><div class="label">${l}</div><div class="val">${v}</div></div>`
  ).join("");

  Plotly.newPlot("replay-chart", [
    {
      x: ["Double-Book Collisions", "Untrained Violations", "Waitlist Promotions"],
      y: [n0.double_booked_collisions, n0.untrained_safety_violations, 0],
      type: "bar", name: "Unguarded Naive", marker: { color: "#dc2626" }
    },
    {
      x: ["Double-Book Collisions", "Untrained Violations", "Waitlist Promotions"],
      y: [g1.double_booked_collisions, g1.untrained_safety_violations, g1.waitlist_promotions],
      type: "bar", name: "Guarded Transactional", marker: { color: "#0f766e" }
    }
  ], { barmode: "group", margin: { t: 10, r: 16, b: 36, l: 44 }, legend: { orientation: "h", y: 1.15 } }, { displayModeBar: false });

  document.querySelector("#book-table tbody").innerHTML = s.bookings.slice(0, 10).map(b => {
    const btn = b.status === "pending_tech_approval"
      ? `<button class="sec" onclick="doApprove('${b.booking_id}')">Approve</button>`
      : (b.status === "confirmed" ? `<button class="sec" onclick="doCancel('${b.booking_id}')">Cancel</button>` : b.status);
    return `<tr><td><b>${b.booking_id}</b></td><td>${b.equipment_id}</td><td>${b.researcher_alias}</td><td>${b.user_cert_tier}</td><td>${b.start_utc}</td><td>${b.status}</td><td>${btn}</td></tr>`;
  }).join("");

  document.querySelector("#eq-table tbody").innerHTML = s.equipment.map(e =>
    `<tr><td><b>${e.equipment_id}</b></td><td>${e.name}</td><td>${e.required_tier}</td><td>${e.room}</td><td>${e.maintenance_hold ? "HOLD: " + e.issue_note : "Operational"}</td></tr>`
  ).join("");
}

async function doApprove(bid) {
  const res = await fetch(`/api/bookings/${bid}/approve`, { method: "POST", headers: { "X-Role": currentRole() } });
  const d = await res.json();
  document.getElementById("book-msg").innerText = res.ok ? `Approved ${d.booking_id} -> confirmed` : `HTTP ${res.status}: ${d.detail}`;
  await refresh();
}

async function doCancel(bid) {
  const res = await fetch(`/api/bookings/${bid}/cancel`, { method: "POST" });
  const d = await res.json();
  document.getElementById("book-msg").innerText = d.promoted_waitlist_id
    ? `Cancelled ${bid}; auto-promoted waitlist ${d.promoted_waitlist_id}`
    : `Cancelled ${bid}`;
  await refresh();
}

document.getElementById("book-btn").addEventListener("click", async () => {
  const payload = {
    equipment_id: document.getElementById("b-eq").value,
    researcher_alias: document.getElementById("b-alias").value,
    user_cert_tier: document.getElementById("b-cert").value,
    local_start_iso: document.getElementById("b-start").value,
    duration_hours: 1,
    tz_name: document.getElementById("b-tz").value
  };
  const res = await fetch("/api/bookings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const body = await res.json();
  document.getElementById("book-msg").innerText = res.ok
    ? `Booked ${body.booking_id} (${body.status}) at ${body.start_utc}`
    : `Guard (HTTP ${res.status}): ${body.detail.detail || body.detail}`;
  await refresh();
});

refresh();
