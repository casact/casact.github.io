(() => {
  const card = document.querySelector(".cas-heatmap-card[data-today]");
  if (!card) return;

  const title = card.querySelector(".cas-heatmap-title");
  const rolling = card.querySelector("svg");
  card.innerHTML = `
    <div class="cas-calendar-header">
      <div class="cas-years">
        <button type="button" aria-haspopup="menu" aria-expanded="false"
                aria-controls="cas-year-menu">Last 12 months</button>
        <div id="cas-year-menu" role="menu" aria-label="Contribution year" hidden>
          <div class="cas-year-heading" aria-hidden="true">Select a year</div>
          <div class="cas-year-options" role="group"></div>
        </div>
      </div>
    </div>
    <div class="cas-calendar-frame">
      <div class="cas-calendar"></div>
      <details class="cas-counting">
        <summary>Learn how we count contributions</summary>
        Public commits on default branches, pull requests opened and issues opened
        in CAS repositories. Dates are in UTC. Bot accounts are excluded.
        Earlier years include history from transferred repositories.
      </details>
    </div>
    <div class="cas-calendar-error" role="alert"></div>
    <div class="cas-feed-header">
      <h3>Contribution activity</h3>
      <button type="button" hidden>View all activity</button>
    </div>
    <div class="cas-feed" aria-live="polite"></div>
    <button class="cas-more" type="button" hidden>Show more activity</button>`;
  const years = card.querySelector(".cas-years");
  const trigger = years.querySelector("button");
  const menu = years.querySelector('[role="menu"]');
  const options = years.querySelector(".cas-year-options");
  const calendar = card.querySelector(".cas-calendar");
  const error = card.querySelector(".cas-calendar-error");
  const feed = card.querySelector(".cas-feed");
  const reset = card.querySelector(".cas-feed-header button");
  const more = card.querySelector(".cas-more");
  card.querySelector(".cas-calendar-header").prepend(title);

  const github = "https://github.com/";
  const kinds = {
    commit: ["Created", "commit", "fa-code-commit"],
    pull: ["Opened", "pull request", "fa-code-pull-request"],
    issue: ["Opened", "issue", "fa-circle-dot"],
  };
  const format = (date, options) => new Date(date).toLocaleDateString("en-US", {
    timeZone: "UTC", ...options,
  });
  const quantity = (n, word, plural = word + "s") =>
    n.toLocaleString("en-US") + " " + (n === 1 ? word : plural);

  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function link(text, href) {
    const a = element("a", "", text);
    a.href = href;
    return a;
  }

  function user({ login, name }) {
    if (!login) return name || "Unknown author";
    const a = link("@" + login, github + encodeURIComponent(login));
    if (name) a.title = name;
    return a;
  }

  function groupBy(items, key) {
    const groups = new Map();
    for (const item of items) {
      const id = key(item);
      if (!groups.has(id)) groups.set(id, []);
      groups.get(id).push(item);
    }
    return [...groups].sort((a, b) => b[1].length - a[1].length);
  }

  function repository(repo, items, max, singleDay) {
    const kind = items[0].kind;
    const url = github + "casact/" + encodeURIComponent(repo);
    const row = element("details", "cas-repo-activity");
    const summary = element("summary", "");
    const label = element("span", "cas-activity-label");
    label.append(link("casact/" + repo, url), " ", element("span", "cas-item-count",
      quantity(items.length, kinds[kind][1])));
    const authors = element("span", "cas-authors");
    groupBy(items, item => item.login || item.name).forEach(([, entries], index, groups) => {
      if (index) authors.append(", ");
      authors.append(user(entries[0]));
      if (groups.length > 1) authors.append("\u00a0(" + entries.length + ")");
    });
    label.append(authors);
    summary.append(label);
    if (kind === "commit") {
      const bar = element("span", "cas-commit-bar");
      bar.style.width = (100 * items.length / max) + "%";
      summary.append(bar);
    }
    row.append(summary);
    row.addEventListener("toggle", () => {
      if (!row.open || row.querySelector("ul")) return;
      const list = element("ul", "cas-events");
      for (const item of items) {
        const li = element("li", "");
        const slug = kind === "issue" ? "issues" : kind;
        const prefix = kind === "commit" ? item.id.slice(0, 7) : "#" + item.id;
        const itemLink = link(item.title || prefix, url + "/" + slug + "/" + encodeURIComponent(item.id));
        const byline = element("span", "cas-byline");
        byline.append(prefix, " · ");
        if (item.login && item.name && item.name !== item.login) byline.append(item.name, " ");
        byline.append(user(item));
        if (!singleDay) byline.append(" · " + format(item.date, { month: "short", day: "numeric" }));
        li.append(itemLink, byline);
        list.append(li);
      }
      row.append(list);
    });
    return row;
  }

  function activity(kind, items, singleDay) {
    const [verb, noun, icon] = kinds[kind];
    const repos = groupBy(items, item => item.repo);
    const block = element("details", "cas-activity");
    block.open = true;
    const summary = element("summary", "");
    const badge = element("span", "cas-activity-icon");
    badge.append(element("i", "fa-solid " + icon));
    badge.setAttribute("aria-hidden", "true");
    summary.append(badge, verb + " " + quantity(items.length, noun) + " in " +
      quantity(repos.length, "repository", "repositories"));
    block.append(summary);
    for (const [repo, entries] of repos) {
      block.append(repository(repo, entries, repos[0][1].length, singleDay));
    }
    return block;
  }

  function timeline(events, day) {
    const section = element("section", "cas-month");
    const date = events[0].date;
    const heading = element("h4", "", format(date, day ? { dateStyle: "long" } : { month: "long" }));
    if (day) heading.append(element("span", "", " · " + quantity(events.length, "contribution")));
    else heading.append(element("span", "", " " + date.slice(0, 4)));
    section.append(heading);
    for (const kind of Object.keys(kinds)) {
      const items = events.filter(item => item.kind === kind);
      if (items.length) section.append(activity(kind, items, !!day));
    }
    return section;
  }

  async function load(file, signal) {
    const response = await fetch("_static/contributions/" + file, { signal, cache: "no-cache" });
    if (!response.ok) throw new Error(response.status);
    return response;
  }

  function failed(container, retry) {
    const button = element("button", "", "Try again");
    button.type = "button";
    button.onclick = retry;
    container.replaceChildren("Could not load contributions. ", button);
  }

  let activeDates, months, selected, feedRequest, yearRequest;
  const cache = new Map();

  async function showMonth(day = null, append = false) {
    feedRequest?.abort();
    feedRequest = new AbortController();
    const { signal } = feedRequest;
    if (!append) feed.replaceChildren();
    more.hidden = true;
    const month = day ? day.slice(0, 7) : months[0];
    if (!month) {
      feed.textContent = "No contributions this year.";
      return;
    }
    const status = element("div", "cas-load", "Loading activity…");
    feed.append(status);
    try {
      if (!cache.has(month)) {
        const response = await load(month + ".json", signal);
        const entries = await response.json();
        if (signal.aborted) return;
        cache.set(month, entries);
      }
      const entries = cache.get(month);
      const dates = day ? [day] : activeDates.filter(date => date.startsWith(month));
      const events = dates.flatMap(date => entries[date].map(item => ({ ...item, date })));
      status.replaceWith(timeline(events, day));
      if (!day) months.shift();
      more.hidden = !!day || !months.length;
    } catch {
      if (!signal.aborted) failed(status, () => {
        status.remove();
        showMonth(day, append);
      });
    }
  }

  function selectDay(day) {
    selected?.setAttribute("aria-pressed", "false");
    selected = day;
    selected?.setAttribute("aria-pressed", "true");
    reset.hidden = !day;
    months = [...new Set(activeDates.map(date => date.slice(0, 7)))];
    showMonth(day?.dataset.date);
  }

  reset.onclick = () => {
    selected.focus();
    selectDay(null);
  };
  more.onclick = () => showMonth(null, true);
  card.addEventListener("keydown", event => {
    if (event.key === "Escape" && selected) reset.click();
  });

  function showCalendar(svg, year) {
    const days = [...svg.querySelectorAll("rect[data-date]")];
    activeDates = days.map(day => day.dataset.date).reverse();
    title.textContent = quantity(Number(svg.dataset.total), "contribution") +
      (year ? " in " + year : " in the last year");
    calendar.replaceChildren(svg);
    const cells = svg.querySelectorAll(".cas-heatmap-cell");
    const end = cells[cells.length - 1].getBoundingClientRect().right;
    calendar.scrollLeft += end - calendar.getBoundingClientRect().right + 12;
    svg.setAttribute("role", "group");
    let current = days[days.length - 1];
    days.forEach((day, index) => {
      day.setAttribute("role", "button");
      day.setAttribute("aria-pressed", "false");
      const tooltip = day.querySelector("title").textContent;
      day.setAttribute("aria-label", tooltip.replace(/\.$/, ", " + day.dataset.date.slice(0, 4)));
      day.tabIndex = day === current ? 0 : -1;
      day.onfocus = () => {
        current.tabIndex = -1;
        current = day;
        day.tabIndex = 0;
      };
      day.onclick = () => {
        day.focus();
        selectDay(selected === day ? null : day);
      };
      day.onkeydown = event => {
        const key = event.key;
        if (key === "Enter" || key === " ") {
          event.preventDefault();
          day.onclick();
        } else if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(key)) {
          event.preventDefault();
          const step = key === "ArrowLeft" || key === "ArrowUp" ? -1 : 1;
          days[index + step]?.focus();
        }
      };
    });
    selectDay(null);
  }

  async function selectYear(option) {
    const year = option.value;
    yearRequest?.abort();
    yearRequest = new AbortController();
    const { signal } = yearRequest;
    error.replaceChildren();
    try {
      let svg = rolling;
      if (year) {
        const response = await load(year + ".svg", signal);
        const text = await response.text();
        if (signal.aborted) return;
        svg = new DOMParser().parseFromString(text, "image/svg+xml").querySelector(".cas-heatmap-svg");
        if (!svg) throw new Error("Missing calendar");
      }
      showCalendar(svg, year);
      options.querySelector('[aria-checked="true"]').setAttribute("aria-checked", "false");
      option.setAttribute("aria-checked", "true");
      trigger.textContent = option.textContent;
    } catch {
      if (signal.aborted) return;
      failed(error, () => selectYear(option));
    }
  }

  function toggleMenu(open, focus = true) {
    trigger.setAttribute("aria-expanded", String(open));
    menu.hidden = !open;
    if (open) {
      const bounds = trigger.getBoundingClientRect();
      const below = window.innerHeight - bounds.bottom;
      menu.classList.toggle("cas-above", below < 340 && bounds.top > below);
      options.querySelector('[aria-checked="true"]').focus();
    } else if (focus) {
      trigger.focus({ preventScroll: true });
    }
  }

  function addYear(year) {
    const option = element("button", "", year || "Last 12 months");
    option.type = "button";
    option.value = year;
    option.tabIndex = -1;
    option.setAttribute("role", "menuitemradio");
    option.setAttribute("aria-checked", String(!year));
    option.onclick = () => {
      toggleMenu(false);
      selectYear(option);
    };
    options.append(option);
  }

  addYear("");
  for (let year = Number(card.dataset.today.slice(0, 4)); year >= Number(card.dataset.firstYear); year--) {
    addYear(year);
  }
  trigger.onclick = () => toggleMenu(menu.hidden);
  years.addEventListener("keydown", event => {
    const { key, target } = event;
    if ((key === "Escape" || key === "Tab") && !menu.hidden) {
      event.stopPropagation();
      toggleMenu(false);
    } else if (["ArrowDown", "ArrowUp", "Home", "End"].includes(key)) {
      event.preventDefault();
      if (menu.hidden) toggleMenu(true);
      const first = options.firstElementChild;
      const last = options.lastElementChild;
      if (key === "Home") first.focus();
      if (key === "End") last.focus();
      if (key === "ArrowDown") (target === trigger ? first : target.nextElementSibling || first).focus();
      if (key === "ArrowUp") (target.previousElementSibling || last).focus();
    }
  });
  function dismissMenu(event) {
    if (!menu.hidden && !years.contains(event.target)) toggleMenu(false, false);
  }
  document.addEventListener("pointerdown", dismissMenu);
  document.addEventListener("focusin", dismissMenu);
  showCalendar(rolling, "");
})();
