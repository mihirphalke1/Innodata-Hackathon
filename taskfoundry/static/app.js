const byId = id => document.getElementById(id);
const tabNames = ["requirements", "validation", "package"];
const state = {
  config: null,
  run: null,
  runId: null,
  selected: null,
  activeTab: "requirements",
  submitting: false,
  networkIssue: "",
  pollFailures: 0,
  pollTimer: undefined,
  polling: false,
  logToken: 0,
  logSignature: null,
  signatures: {},
};

const ui = {
  seed: byId("seed"), mode: byId("mode"), build: byId("build"),
  buildText: byId("build-text"), modeNote: byId("mode-note"), retry: byId("retry"),
  runStatus: byId("run-status"), runMessage: byId("run-message"),
  indicator: byId("run-indicator"), batchDownload: byId("batch-download"),
  list: byId("task-list"), count: byId("task-count"), heading: byId("inspector-heading"),
  summary: byId("task-summary"), variation: byId("task-variation"), empty: byId("empty-evidence"),
  tabs: byId("tabs-wrap"), logDetails: byId("log-details"), logStatus: byId("log-status"),
  logRetry: byId("log-retry"), logText: byId("log-text"),
};

const rows = new Map();
const statusNames = {
  passed: "Passed", failed: "Failed", rejected: "Rejected",
  invalid: "Invalid run", unavailable: "Unavailable", running: "Running",
  queued: "Queued", pending: "Pending", generated: "Generated",
  verified: "Verified", completed: "Complete", caught: "Caught", survived: "Survived",
  validated: "Harbor pass", "local-only": "Local pass",
};

function make(tag, className = "", value) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (value !== undefined) element.textContent = value;
  return element;
}

function setText(element, value) {
  if (element.textContent !== value) element.textContent = value;
}

function statusLabel(status, specialLabel) {
  const badge = make("span", "status-label", specialLabel || statusNames[status] || "Pending");
  if (["passed", "verified", "completed", "caught", "validated", "local-only"].includes(status)) {
    badge.dataset.tone = "good";
  } else if (["failed", "rejected", "invalid", "survived"].includes(status)) {
    badge.dataset.tone = "bad";
  }
  return badge;
}

async function request(url, options, isText = false) {
  const response = await fetch(url, {cache: "no-store", ...options});
  if (!response.ok) {
    let message;
    try {
      message = (await response.json()).error;
    } catch {
      message = undefined;
    }
    const error = new Error(typeof message === "string" ? message : `Request failed (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return isText ? response.text() : response.json();
}

function activeRun() {
  return Boolean(state.runId) && (!state.run || ["queued", "running"].includes(state.run.status));
}

function safeLink(value) {
  return typeof value === "string" && /^\/api\/(?!\/)/.test(value) ? value : "";
}

function writeRunId(value) {
  try {
    if (value) sessionStorage.setItem("taskfoundry.run", value);
    else sessionStorage.removeItem("taskfoundry.run");
  } catch {
    // The current run remains usable when browser storage is disabled.
  }
}

function readRunId() {
  try {
    return sessionStorage.getItem("taskfoundry.run");
  } catch {
    return null;
  }
}

function checkoutLabel(config) {
  if (!config.repo) return "Checkout unavailable";
  const simple = config.repo.replace(/^https:\/\/github\.com\//, "").replace(/\.git$/, "");
  return [simple, config.tag].filter(Boolean).join(" · ");
}

function renderControls() {
  const config = state.config;
  const busy = state.submitting || activeRun();
  ui.seed.disabled = !config || busy;
  ui.mode.disabled = !config || busy;
  ui.build.disabled = !config?.baseline_available || busy;
  setText(ui.buildText, busy ? "Building and validating…" : "Build and validate");

  let modeNote = "Checking the local workspace…";
  if (config) {
    if (!config.baseline_available) modeNote = "The pinned Click checkout is unavailable. Prepare it using the README and retry.";
    else if (!config.harbor_available) modeNote = `Harbor ${config.harbor_version || "0.25.x"} or Docker is unavailable. Local pytest evidence is still available.`;
    else if (ui.mode.value === "harbor") modeNote = `Run pytest plus the Harbor ${config.harbor_version || "0.25.x"} NOP and Oracle trials.`;
    else modeNote = "Run local pytest checks. Choose Harbor to add container trial evidence.";
  }
  setText(ui.modeNote, modeNote);
  ui.retry.hidden = !state.networkIssue && (!config || config.baseline_available && config.harbor_available);
  setText(ui.retry, state.networkIssue ? "Retry connection" : "Refresh setup");

  const download = safeLink(state.run?.download_url);
  ui.batchDownload.hidden = !download;
  if (download) ui.batchDownload.href = download;
  else ui.batchDownload.removeAttribute("href");

  let title = "Checking setup";
  let message = "";
  let tone = "idle";
  if (config) title = config.baseline_available ? "Ready to build" : "Setup required";
  if (state.submitting) {
    title = "Starting the batch";
    tone = "running";
  } else if (state.run) {
    const run = state.run;
    if (activeRun()) {
      title = run.status === "queued" ? "Batch queued" : "Batch in progress";
      tone = "running";
    } else if (run.status === "failed") {
      title = "Batch stopped";
      tone = "error";
    } else {
      const failed = run.tasks?.some(task => ["failed", "rejected", "invalid"].includes(task.status));
      title = failed ? "Batch finished with failed checks" : run.harbor ? "Batch complete" : "Local validation complete";
      tone = failed ? "error" : "complete";
    }
    message = run.error || run.message || "";
  } else if (activeRun()) {
    title = "Reconnecting to the batch";
    tone = "running";
  }
  if (state.networkIssue) {
    title = activeRun() ? "Couldn’t refresh this run" : "Connection needs attention";
    message = state.networkIssue;
    tone = "error";
  }
  ui.indicator.dataset.state = tone;
  setText(ui.runStatus, title);
  setText(ui.runMessage, message);
}

function selectTask(id, explicit = false) {
  if (state.selected !== id) {
    state.selected = id;
    setTab("requirements");
    state.signatures = {};
    ui.logDetails.open = false;
    resetLog();
  }
  renderTasks();
  renderInspector();
  if (explicit && matchMedia("(max-width: 43rem)").matches) ui.heading.focus();
}

function renderTasks() {
  const tasks = state.run?.tasks ?? [];
  const planned = state.config?.families ?? [];
  const present = new Set(tasks.map(task => task.id));
  const showPlanned = !state.run || activeRun();
  const display = [
    ...tasks.map(task => ({...task, planned: false})),
    ...(showPlanned ? planned.filter(task => !present.has(task.id)).map(task => ({...task, planned: true})) : []),
  ];
  if (!present.has(state.selected) && tasks.length) {
    state.selected = tasks[0].id;
    state.signatures = {};
  }
  const count = tasks.length ? `${tasks.length} generated` : showPlanned && planned.length ? `${planned.length} planned` : "No packages";
  setText(ui.count, count);

  const keep = new Set(display.map(task => task.id));
  for (const [id, row] of rows) {
    if (!keep.has(id)) {
      row.remove();
      rows.delete(id);
    }
  }

  let previousRow = null;
  for (const task of display) {
    let row = rows.get(task.id);
    if (!row) {
      row = make("li");
      rows.set(task.id, row);
    }
    const rowTag = task.planned ? "DIV" : "BUTTON";
    if (row.firstChild?.tagName !== rowTag) {
      const control = make(rowTag.toLowerCase(), "task-row");
      if (!task.planned) {
        control.type = "button";
        control.addEventListener("click", () => selectTask(task.id, true));
      }
      control.append(make("span", "task-label"), make("span"));
      row.replaceChildren(control);
    }
    const control = row.firstChild;
    if (!task.planned) control.setAttribute("aria-current", String(task.id === state.selected));
    setText(control.firstChild, task.title || task.id);
    const badge = task.planned ? statusLabel("pending", "Planned") : statusLabel(task.status);
    if (control.lastChild.outerHTML !== badge.outerHTML) control.lastChild.replaceWith(badge);
    if (previousRow ? previousRow.nextSibling !== row : ui.list.firstChild !== row) {
      ui.list.insertBefore(row, previousRow ? previousRow.nextSibling : ui.list.firstChild);
    }
    previousRow = row;
  }
}

function inline(element, string) {
  for (const part of string.split(/(`[^`]+`|\*\*[^*]+\*\*)/)) {
    if (part.startsWith("`") && part.endsWith("`")) element.append(make("code", "", part.slice(1, -1)));
    else if (part.startsWith("**") && part.endsWith("**")) element.append(make("strong", "", part.slice(2, -2)));
    else element.append(part);
  }
  return element;
}

function instructionContent(markdown) {
  const output = document.createDocumentFragment();
  const lines = markdown.split(/\r?\n/);
  let paragraph = [];
  let group = null;
  let fenced = null;
  const flush = () => {
    if (paragraph.length) output.append(inline(make("p"), paragraph.join(" ")));
    paragraph = [];
  };
  for (const line of lines) {
    if (line.trimStart().startsWith("```")) {
      flush();
      group = null;
      if (fenced) {
        output.append(make("pre", "", fenced.join("\n")));
        fenced = null;
      } else fenced = [];
      continue;
    }
    if (fenced) {
      fenced.push(line);
      continue;
    }
    const heading = line.match(/^(#{1,5})\s+(.+)/);
    const bullet = line.match(/^\s*([-*]|\d+\.)\s+(.+)/);
    if (heading) {
      flush();
      group = null;
      output.append(inline(make(heading[1].length <= 2 ? "h3" : "h4"), heading[2]));
    } else if (bullet) {
      flush();
      const tag = /\d/.test(bullet[1]) ? "OL" : "UL";
      if (group?.tagName !== tag) {
        group = make(tag.toLowerCase());
        output.append(group);
      }
      group.append(inline(make("li"), bullet[2]));
    } else if (line.trim()) {
      group = null;
      paragraph.push(line.trim());
    } else {
      flush();
      group = null;
    }
  }
  flush();
  if (fenced?.length) output.append(make("pre", "", fenced.join("\n")));
  return output;
}

function labeledCounts(group, counts) {
  if (!counts || !Number.isFinite(counts.total)) return "";
  const values = ["passed", "failed", "skipped"]
    .filter(key => Number.isFinite(counts[key]) && (key !== "skipped" || counts[key]))
    .map(key => `${counts[key]} ${key}`);
  return `${group} · ${values.join(" · ")} · ${counts.total} total`;
}

function renderCheck(check) {
  const item = make("li");
  const heading = make("div", "evidence-heading");
  const baseline = /\b(?:nop|baseline)\b/i.test(check.label || check.id);
  const expectedFailure = baseline && check.status === "passed" && check.feature?.failed > 0 && check.regression?.failed === 0;
  heading.append(make("h4", "", check.label || check.id), statusLabel(check.status, expectedFailure ? "Expected feature failure" : undefined));
  item.append(heading);
  if (check.detail) item.append(make("p", "", check.detail));
  if (Number.isFinite(check.reward) && check.source === "harbor") {
    const reward = make("p", "check-count", "Harbor reward ");
    reward.append(make("code", "", check.reward.toFixed(2)));
    item.append(reward);
  }
  for (const count of [labeledCounts("Feature", check.feature), labeledCounts("Regression", check.regression)]) {
    if (count) item.append(make("p", "check-count", count));
  }
  return item;
}

function renderChecks(checks) {
  const sections = document.createDocumentFragment();
  const harborName = `Harbor ${state.config?.harbor_version || "0.25.x"}`;
  for (const [key, name] of [["local", "Local pytest"], ["harbor", harborName]]) {
    const section = make("section", "check-group");
    section.append(make("h3", "", name));
    const matches = checks.filter(check => check.source === key);
    if (matches.length) {
      const list = make("ul", "evidence-list");
      list.append(...matches.map(renderCheck));
      section.append(list);
    } else {
      const waiting = key === "harbor" && !state.run?.harbor
        ? "This batch uses local pytest validation."
        : "Waiting for verifier evidence.";
      section.append(make("p", "", waiting));
    }
    sections.append(section);
  }
  byId("checks").replaceChildren(sections);
}

function renderMutants(mutants) {
  const parent = byId("mutants");
  parent.replaceChildren(make("h3", "", "Behavior mutations"));
  if (!mutants.length) {
    parent.append(make("p", "panel-note", "Waiting for mutation evidence."));
    return;
  }
  const list = make("ul", "evidence-list");
  for (const mutant of mutants) {
    const item = make("li");
    const heading = make("div", "evidence-heading");
    const outcome = mutant.status === "passed" ? "caught" : mutant.status === "failed" ? "survived" : mutant.status;
    heading.append(make("h4", "", mutant.label || mutant.id), statusLabel(outcome));
    item.append(heading);
    if (mutant.test_id) {
      const evidence = make("p", "", "Linked test ");
      evidence.append(make("code", "", mutant.test_id));
      item.append(evidence);
    }
    if (mutant.detail) item.append(make("p", "", mutant.detail));
    list.append(item);
  }
  parent.append(list);
}

function renderPackage(task) {
  const panel = byId("package");
  panel.replaceChildren();
  const url = safeLink(task.download_url);
  if (url) {
    const action = make("div", "package-actions");
    const link = make("a", "button secondary", "Download task");
    link.href = url;
    action.append(link);
    panel.append(action);
  }
  const files = task.files || [];
  panel.append(make("h3", "", "Package files"));
  if (!files.length) {
    panel.append(make("p", "panel-note", "Waiting for the generated package."));
    return;
  }
  const list = make("ul", "file-list");
  for (const file of files) {
    const row = make("li");
    row.append(make("code", "", file.path));
    if (Number.isFinite(file.bytes)) {
      row.append(make("span", "byte-count", `${new Intl.NumberFormat().format(file.bytes)} B`));
    }
    list.append(row);
  }
  panel.append(list);
  if (!url) panel.append(make("p", "panel-note", "The download is available after packaging completes."));
}

function resetLog() {
  state.logToken += 1;
  state.logSignature = null;
  ui.logText.hidden = true;
  ui.logText.textContent = "";
  ui.logRetry.hidden = true;
  ui.logStatus.textContent = "";
}

async function fetchLog(force = false) {
  const task = state.run?.tasks?.find(item => item.id === state.selected);
  if (!task || !state.runId) return;
  const signature = JSON.stringify([state.runId, task.id, task.status, task.checks, task.mutants]);
  if (!force && signature === state.logSignature) return;
  state.logSignature = signature;
  const token = ++state.logToken;
  if (ui.logText.hidden) ui.logStatus.textContent = "Loading verifier log…";
  try {
    const log = await request(`/api/runs/${encodeURIComponent(state.runId)}/tasks/${encodeURIComponent(task.id)}/log`, undefined, true);
    if (token !== state.logToken) return;
    setText(ui.logText, log);
    ui.logText.hidden = !log;
    ui.logStatus.textContent = log ? "" : "No verifier log is available yet.";
  } catch (error) {
    if (token !== state.logToken) return;
    ui.logStatus.textContent = error.status === 404 ? "No verifier log is available yet." : "Couldn’t load the verifier log.";
    state.logSignature = null;
  }
  if (token === state.logToken) ui.logRetry.hidden = false;
}

function updatePart(key, value, update) {
  const serialized = JSON.stringify(value);
  if (serialized !== state.signatures[key]) {
    update();
    state.signatures[key] = serialized;
  }
}

function renderInspector() {
  const task = state.run?.tasks?.find(item => item.id === state.selected);
  ui.empty.hidden = Boolean(task);
  ui.tabs.hidden = !task;
  setText(ui.heading, task?.title || "Batch evidence");
  setText(ui.summary, task?.summary || "Build a batch to inspect its requirements, test evidence, and package files.");
  ui.variation.hidden = !task?.variation;
  setText(ui.variation, task?.variation ? `Variation · ${task.variation}` : "");
  if (!task) return;
  updatePart("requirements", task.instruction || "", () => {
    byId("requirements").replaceChildren(task.instruction ? instructionContent(task.instruction) : make("p", "panel-note", "Waiting for the generated requirements."));
  });
  updatePart("checks", [state.config?.harbor_version, task.checks, state.run.harbor], () => renderChecks(task.checks || []));
  updatePart("mutants", task.mutants || [], () => renderMutants(task.mutants || []));
  updatePart("package", [task.files, task.download_url], () => renderPackage(task));
  if (!ui.logDetails.hidden && ui.logDetails.open) void fetchLog();
}

function setTab(name) {
  state.activeTab = name;
  for (const tab of tabNames) {
    const selected = tab === name;
    const button = byId(`tab-${tab}`);
    button.setAttribute("aria-selected", String(selected));
    button.tabIndex = selected ? 0 : -1;
    byId(tab).hidden = !selected;
  }
}

function render() {
  renderControls();
  renderTasks();
  renderInspector();
}

async function refreshSetup() {
  try {
    const config = await request("/api/config");
    const initial = !state.config;
    state.config = config;
    state.networkIssue = "";
    setText(byId("repo-label"), checkoutLabel(config));
    setText(byId("commit-label"), config.commit || "");
    ui.mode.querySelector('[value="harbor"]').disabled = !config.harbor_available;
    if (initial || !ui.seed.value) ui.seed.value = config.default_seed ?? 42;
    if (initial || !config.harbor_available) ui.mode.value = config.harbor_available ? "harbor" : "local";
  } catch (error) {
    setText(byId("repo-label"), "Checkout unavailable");
    state.networkIssue = error.message || "Couldn’t read the workspace configuration.";
  }
  render();
}

function schedulePoll() {
  clearTimeout(state.pollTimer);
  if (!activeRun()) return;
  const delay = Math.min(8000, 800 * 2 ** state.pollFailures);
  state.pollTimer = setTimeout(poll, delay);
}

async function poll() {
  if (state.polling || !state.runId) return;
  const id = state.runId;
  state.polling = true;
  try {
    const run = await request(`/api/runs/${encodeURIComponent(id)}`);
    if (id !== state.runId) return;
    state.run = run;
    state.pollFailures = 0;
    state.networkIssue = "";
    if (Number.isInteger(run.seed)) ui.seed.value = run.seed;
    if (typeof run.harbor === "boolean") ui.mode.value = run.harbor ? "harbor" : "local";
  } catch (error) {
    if (id !== state.runId) return;
    state.pollFailures += 1;
    state.networkIssue = error.status === 404
      ? "This run is unavailable. Start a new batch."
      : "Retry now or wait for the next automatic refresh.";
    if (error.status === 404) {
      state.runId = null;
      writeRunId(null);
    }
  } finally {
    state.polling = false;
    render();
    schedulePoll();
  }
}

byId("run-form").addEventListener("submit", async event => {
  event.preventDefault();
  const seed = ui.seed.valueAsNumber;
  if (!Number.isInteger(seed) || seed < 0 || seed > 2147483647 || activeRun() || state.submitting) return;
  state.submitting = true;
  state.networkIssue = "";
  renderControls();
  try {
    const result = await request("/api/runs", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({seed, harbor: ui.mode.value === "harbor"}),
    });
    if (!result?.id) throw new Error("The server did not return a run identifier.");
    state.run = null;
    state.runId = result.id;
    state.selected = null;
    state.pollFailures = 0;
    state.signatures = {};
    ui.logDetails.open = false;
    resetLog();
    setTab("requirements");
    writeRunId(result.id);
    void poll();
  } catch (error) {
    state.networkIssue = error.message || "Couldn’t start the batch.";
  } finally {
    state.submitting = false;
    render();
  }
});

ui.mode.addEventListener("change", renderControls);
ui.retry.addEventListener("click", () => {
  if (activeRun()) {
    clearTimeout(state.pollTimer);
    void poll();
  } else void refreshSetup();
});

for (const [index, name] of tabNames.entries()) {
  const button = byId(`tab-${name}`);
  button.addEventListener("click", () => setTab(name));
  button.addEventListener("keydown", event => {
    const keys = {
      ArrowRight: (index + 1) % tabNames.length,
      ArrowLeft: (index + tabNames.length - 1) % tabNames.length,
      Home: 0,
      End: tabNames.length - 1,
    };
    if (!Object.hasOwn(keys, event.key)) return;
    event.preventDefault();
    const target = tabNames[keys[event.key]];
    setTab(target);
    byId(`tab-${target}`).focus();
  });
}

ui.logDetails.addEventListener("toggle", () => {
  if (ui.logDetails.open) void fetchLog();
});
ui.logRetry.addEventListener("click", () => void fetchLog(true));
ui.seed.min = "0";
ui.seed.max = "2147483647";

async function start() {
  await refreshSetup();
  state.runId = readRunId();
  if (state.runId) void poll();
}

void start();
