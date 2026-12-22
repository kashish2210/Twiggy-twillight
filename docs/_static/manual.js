(() => {
  "use strict";
  const get = id => document.getElementById(id);
  const toggle = get("mobile-nav");
  if (!toggle) return;

  // Keep the mobile menu and the search shortcut on every documentation page.
  function openMenu(show) {
    toggle.setAttribute("aria-expanded", String(show));
    get("pages").classList.toggle("open", show);
  }
  toggle.onclick = () => openMenu(toggle.getAttribute("aria-expanded") !== "true");
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
      openMenu(false);
      toggle.focus();
    }
    if (event.key !== "/" || event.ctrlKey || event.altKey || event.metaKey ||
        event.target.matches("input, select, textarea, [contenteditable]")) return;
    event.preventDefault();
    if (toggle.offsetWidth) openMenu(true);
    document.querySelector(".search-docs input").focus();
  });

  if (!get("menu-data")) return;
  const menu = JSON.parse(get("menu-data").textContent);
  const cities = [...new Set(menu.map(row => row.city))];
  const dietNames = {veg:"Veg", egg:"Egg", nonveg:"Non-veg"};
  const pageSize = 8;
  let matches = [], chosen, page = 0;

  // Numeric middle of the filtered observations, including even-length samples.
  function median(key) {
    if (!matches.length) return "—";
    const values = matches.map(r => r[key]).sort((a,b) => a-b);
    const half = Math.floor(values.length / 2);
    return (values[half] + values[Math.floor((values.length - 1) / 2)]) / 2;
  }

  // Match the public Python tutorial. The explorer supports one excluded tag at a time.
  function qualifies(row) {
    const diet = get("diet").value;
    const ok = diet === "nonveg" ||
      (diet === "eggetarian" && row.veg_type !== "nonveg") ||
      (row.veg_type === "veg" && (diet === "veg" || row.jain_friendly));
    return ok && (!get("city").value || row.city === get("city").value) &&
      !row.allergens.includes(get("exclude").value) &&
      row.price <= Number(get("budget").value) && row.eta_minutes <= Number(get("minutes").value);
  }

  // Show the selected row through text content, keeping menu strings out of markup.
  function describe(row) {
    const box = get("selection");
    box.replaceChildren();
    if (!row) {
      box.textContent = "No matching dishes. Raise a limit or reset the filters.";
      return;
    }
    const title = document.createElement("strong");
    title.textContent = row.name + " · ₹" + row.price + " · " + row.eta_minutes + " min";
    const subtitle = document.createElement("span");
    subtitle.textContent = row.city + " / " + row.restaurant + " · " +
      row.prep_minutes + " min prep + " + row.travel_minutes + " min travel";
    box.append(title, subtitle);
  }

  // Synchronize the selected point, description and any visible matching table row.
  function select(row) {
    chosen = row;
    for (const node of document.querySelectorAll("[data-dish]")) {
      const selected = node.dataset.dish === row?.id;
      node.classList.toggle("selected", selected);
      if (node.matches("button")) node.setAttribute("aria-pressed", String(selected));
    }
    describe(row);
  }

  // Fixed scales keep before/after views comparable. The table provides keyboard access.
  function drawPlot() {
    const plot = get("plot");
    const width = Math.max(215, plot.clientWidth);
    const h = 234, left = 38, right = width - 18, base = h - 40, top = 12;
    const x = price => left + price / 500 * (right - left);
    const y = eta => base - eta / 60 * (base - top);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 " + width + " " + h);
    svg.setAttribute("role","img");
    svg.setAttribute("aria-label", matches.length +
      " dishes by price in rupees and delivery time in minutes. All values in the table below.");
    function shape(tag, props, label) {
      const node = document.createElementNS(svg.namespaceURI, tag);
      for (const [key, value] of Object.entries(props)) node.setAttribute(key, value);
      if (label !== undefined) node.textContent = label;
      svg.append(node);
      return node;
    }
    for (const n of [0,15,30,45,60]) {
      shape("line",{x1:left, x2:right, y1:y(n), y2:y(n)});
      shape("text",{x:left-8,y:y(n)+4,"text-anchor":"end"}, n);
    }
    for (const n of (width < 350 ? [0,250,500] : [0,100,200,300,400,500])) {
      shape("text",{x:x(n), y:base+17, "text-anchor":"middle"}, "₹" + n);
    }
    shape("text",{x:width/2+10, y:h-2,"text-anchor":"middle"},"Price per dish");
    shape("text",{transform:"translate(10 103) rotate(-90)", "text-anchor":"middle"},"Minutes");
    for (const row of matches) {
      const point = shape("circle",{cx:x(row.price),cy:y(row.eta_minutes),
        r:width < 350 ? 3.6 : 4.6, class:row.veg_type, "data-dish":row.id});
      point.addEventListener("pointerenter", () => describe(row));
      point.addEventListener("pointerleave", () => describe(chosen));
      point.addEventListener("click", () => {
        select(row);
        page = Math.floor(matches.indexOf(row) / pageSize);
        drawTable();
      });
    }
    plot.replaceChildren(svg);
    select(chosen);
  }

  // Each city is a button so keyboard users can focus a city or clear it again.
  function drawBars() {
    const area = get("bars");
    cities.forEach((city, i) => {
      const local = matches.filter(row => row.city === city);
      const fast = local.filter(row => row.eta_minutes <= 30).length;
      let button = area.children[i];
      if (!button) {
        button = document.createElement("button");
        button.type = "button";
        const track = document.createElement("span");
        track.append(document.createElement("i"));
        button.append(document.createTextNode(city),track,document.createElement("b"));
        button.onclick = () => {
          get("city").value = get("city").value === city ? "" : city;
          refresh();
        };
        area.append(button);
      }
      button.setAttribute("aria-pressed", String(city === get("city").value));
      button.setAttribute("aria-label", city + ", " + fast + " within 30 minutes, " + local.length + " matches");
      button.querySelector("i").style.width = fast / 24 * 100 + "%";
      button.querySelector("b").textContent = fast + " / " + local.length;
    });
    const stats = get("stats");
    stats.replaceChildren();
    for (const [label, value] of [
      ["Median price", matches.length ? "₹" + median("price") : "—"],
      ["Median delivery", matches.length ? median("eta_minutes") + " min" : "—"]
    ]) {
      const entry = document.createElement("span");
      const amount = document.createElement("strong");
      amount.textContent = value;
      entry.append(label,amount);
      stats.append(entry);
    }
  }

  // A paginated text equivalent of the graph, also usable without a pointer.
  function drawTable() {
    const body = get("rows"), start = page * pageSize;
    body.replaceChildren();
    for (const row of matches.slice(start, start + pageSize)) {
      const tr = body.insertRow();
      tr.dataset.dish = row.id;
      const cell = tr.insertCell();
      const button = document.createElement("button");
      button.textContent = row.name;
      button.dataset.dish = row.id;
      button.onclick = () => select(row);
      const detail = document.createElement("small");
      detail.textContent = row.id + " · " + row.restaurant;
      cell.append(button, detail);
      for (const value of [row.city, row.jain_friendly ? "Veg · Jain" : dietNames[row.veg_type],
           row.allergens.join(", ").replaceAll("_"," ") || "None listed", row.spice_level + "/5",
           "₹" + row.price, row.eta_minutes + " min"]) tr.insertCell().textContent = value;
    }
    get("prev").disabled = page === 0;
    get("next").disabled = start + pageSize >= matches.length;
    get("page-info").textContent = !matches.length ? "No results" :
      (start+1) + "–" + Math.min(start+pageSize, matches.length) + " of " + matches.length;
    select(chosen);
  }

  // Filter first, then order only the surviving rows and rebuild all derived views.
  function refresh() {
    const key = get("sort").value;
    matches = menu.filter(qualifies).sort((a,b) => typeof a[key] === "string" ?
      a[key].localeCompare(b[key]) : a[key]-b[key]);
    page = 0;
    chosen = matches[0];
    get("money").textContent = "₹" + get("budget").value;
    get("duration").textContent = get("minutes").value + " min";
    get("budget").setAttribute("aria-valuetext", get("money").textContent);
    get("minutes").setAttribute("aria-valuetext", get("duration").textContent);
    get("summary").textContent = matches.length + " of " + menu.length + " dishes";
    drawBars();
    drawPlot();
    drawTable();
  }

  get("filters").oninput = refresh;
  get("clear-filters").onclick = () => {
    get("filters").reset();
    get("sort").selectedIndex = 0;
    refresh();
  };
  get("filters").onsubmit = event => event.preventDefault();
  get("sort").onchange = refresh;
  get("preset").onclick = () => {
    get("city").value = "Bengaluru";
    get("diet").value = "veg";
    get("exclude").value = "";
    get("budget").value = "300";
    get("minutes").value = "30";
    refresh();
  };
  get("prev").onclick = () => { page--; drawTable(); };
  get("next").onclick = () => { page++; drawTable(); };
  get("interactive").hidden = false;
  refresh();
  new ResizeObserver(drawPlot).observe(get("plot"));
})();
