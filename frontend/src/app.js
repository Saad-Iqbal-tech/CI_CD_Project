"use strict";

const STATUS = { todo: "To do", in_progress: "In progress", done: "Done" };
const PRIORITY = { low: "Low", medium: "Medium", high: "High" };
const state = { tasks: [], users: [], stats: null, servedBy: "", taskVersion: "", uiVersion: "" };
const $ = (selector) => document.querySelector(selector);

/* ---------- REST API ---------- */

async function api(method, path, body) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Can't reach TaskFlow. Check your connection and try again.");
  }
  if (path.startsWith("/api/tasks") && response.headers.has("X-Served-By")) {
    state.servedBy = response.headers.get("X-Served-By");
    state.taskVersion = response.headers.get("X-App-Version");
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(errorText(data, response.status));
  return data;
}

function errorText(data, status) {
  if (typeof data?.detail === "string") return data.detail;
  if (Array.isArray(data?.detail)) {
    return data.detail.map((e) => `${e.loc.at(-1)}: ${e.msg}`).join(". ");
  }
  return `The service returned an error (${status}). Try again shortly.`;
}

/* ---------- Loading ---------- */

async function refresh() {
  // Each service is loaded separately, so one failing does not blank the other.
  const results = await Promise.allSettled([
    api("GET", "/api/tasks?limit=500").then((tasks) => { state.tasks = tasks; }),
    api("GET", "/api/tasks/stats").then((stats) => { state.stats = stats; }),
    api("GET", "/api/users").then((users) => { state.users = users; }),
  ]);
  const failures = [...new Set(results.filter((r) => r.status === "rejected").map((r) => r.reason.message))];
  $("#load-error").hidden = failures.length === 0;
  $("#load-error").textContent = failures.join(" ");
  render();
}

/* ---------- Rendering (textContent only, so user input is never run as HTML) ---------- */

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function options(select, entries, selected) {
  select.replaceChildren(...entries.map(([value, label]) => new Option(label, value)));
  select.value = selected;
  if (select.selectedIndex === -1) select.selectedIndex = 0;
}

const userEntries = () => state.users.map((u) => [String(u.id), u.name]);

function userName(id) {
  if (id === null) return "Nobody";
  return state.users.find((u) => u.id === id)?.name ?? `Removed user ${id}`;
}

function today() {
  const d = new Date();
  return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function render() {
  renderStats();
  renderTasks();
  renderUsers();
  $("#build-info").textContent = `TaskFlow ${state.uiVersion}` +
    (state.servedBy ? `. Task Service ${state.taskVersion}, answered by ${state.servedBy}.` : "");
}

function renderStats() {
  const stats = state.stats;
  if (!stats) return;
  for (const key of ["total", "todo", "in_progress", "done", "overdue"]) {
    $(`#stat-${key}`).textContent = stats[key];
  }
  $("#stat-completion").textContent = `${Math.round(stats.completion_percent)}%`;
  $("#overdue-wrap").hidden = stats.overdue === 0;
  for (const key of Object.keys(STATUS)) $(`.seg.${key}`).style.flexGrow = stats[key];
  $("#flow").setAttribute("aria-label",
    Object.entries(STATUS).map(([key, label]) => `${label}: ${stats[key]}`).join(", "));
}

function renderTasks() {
  const filter = $("#filter-user");
  options(filter, [["", "Everyone"], ["none", "Nobody"], ...userEntries()], filter.value);
  const visible = state.tasks.filter((t) =>
    filter.value === "" || String(t.assigned_user_id ?? "none") === filter.value);

  for (const status of Object.keys(STATUS)) {
    const tasks = visible.filter((t) => t.status === status);
    const empty = { todo: "Nothing waiting. Create a task to get started.", in_progress: "Nothing in progress.", done: "Nothing finished yet." };
    $(`[data-lane="${status}"]`).replaceChildren(
      ...(tasks.length ? tasks.map(taskCard) : [el("li", { className: "empty", textContent: empty[status] })]));
  }
}

function fact(label, value, className = "") {
  return el("div", { className }, el("dt", { textContent: label }), el("dd", { textContent: value }));
}

function taskCard(task) {
  const facts = el("dl", {},
    fact("Assigned to", userName(task.assigned_user_id)),
    fact("Priority", PRIORITY[task.priority], task.priority));
  if (task.due_date) {
    const overdue = task.status !== "done" && task.due_date < today();
    facts.append(fact(overdue ? "Overdue" : "Due", task.due_date, overdue ? "overdue" : ""));
  }

  const status = el("select", { ariaLabel: `Status of ${task.title}` });
  options(status, Object.entries(STATUS), task.status);
  status.addEventListener("change", () => act(
    () => api("PATCH", `/api/tasks/${task.id}/status`, { status: status.value }),
    `Moved to ${STATUS[status.value]}`));

  const edit = el("button", { type: "button", className: "quiet edit", textContent: "Edit", ariaLabel: `Edit ${task.title}` });
  edit.addEventListener("click", () => openTask(task));
  const remove = el("button", { type: "button", className: "quiet delete", textContent: "Delete", ariaLabel: `Delete ${task.title}` });
  remove.addEventListener("click", () => confirmDelete(
    `Delete "${task.title}"?`, "This can't be undone.", `/api/tasks/${task.id}`, "Task deleted"));

  const card = el("li", { className: "task" }, el("h3", { textContent: task.title }));
  card.dataset.taskId = task.id;
  if (task.description) card.append(el("p", { className: "description", textContent: task.description }));
  card.append(facts, el("div", { className: "row" }, status, edit, remove));
  return card;
}

function renderUsers() {
  const rows = state.users.map((user) => {
    const edit = el("button", { type: "button", className: "quiet edit", textContent: "Edit", ariaLabel: `Edit ${user.name}` });
    edit.addEventListener("click", () => openUser(user));
    const remove = el("button", { type: "button", className: "quiet delete", textContent: "Delete", ariaLabel: `Delete ${user.name}` });
    remove.addEventListener("click", () => {
      const count = state.tasks.filter((t) => t.assigned_user_id === user.id).length;
      confirmDelete(`Delete ${user.name}?`,
        count ? `${count} assigned task(s) will stay and show a removed user.` : "This can't be undone.",
        `/api/users/${user.id}`, "User deleted");
    });
    const row = el("tr", {},
      el("td", { textContent: user.name }), el("td", { textContent: user.email }),
      el("td", { textContent: user.role }), el("td", {}, edit, remove));
    row.dataset.userId = user.id;
    return row;
  });
  const none = el("tr", {}, el("td", { colSpan: 4, className: "empty", textContent: "No users yet. Create one to assign tasks." }));
  $("#user-rows").replaceChildren(...(rows.length ? rows : [none]));
}

/* ---------- Actions ---------- */

let toastTimer;
function toast(message) {
  const box = $("#toast");
  box.textContent = message;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, 3500);
}

async function act(work, success) {
  try {
    await work();
    toast(success);
  } catch (error) {
    toast(error.message);
  }
  await refresh();
}

function confirmDelete(title, text, path, success) {
  const dialog = $("#confirm-dialog");
  $("#confirm-title").textContent = title;
  $("#confirm-text").textContent = text;
  dialog.returnValue = "";
  dialog.onclose = () => {
    if (dialog.returnValue === "confirm") act(() => api("DELETE", path), success);
  };
  dialog.showModal();
}

function openTask(task) {
  const form = $("#task-form");
  $("#task-dialog-title").textContent = task ? "Edit task" : "New task";
  options(form.assigned_user_id, [["", "Nobody"], ...userEntries()], String(task?.assigned_user_id ?? ""));
  form.title.value = task?.title ?? "";
  form.description.value = task?.description ?? "";
  form.status.value = task?.status ?? "todo";
  form.priority.value = task?.priority ?? "medium";
  form.due_date.value = task?.due_date ?? "";
  openForm(form, () => {
    const body = {
      title: form.title.value,
      description: form.description.value,
      status: form.status.value,
      priority: form.priority.value,
      due_date: form.due_date.value || null,
      assigned_user_id: form.assigned_user_id.value ? Number(form.assigned_user_id.value) : null,
    };
    if (!body.title.trim()) throw new Error("Enter a title for the task.");
    return task ? api("PUT", `/api/tasks/${task.id}`, body) : api("POST", "/api/tasks", body);
  }, task ? "Task saved" : "Task created");
}

function openUser(user) {
  const form = $("#user-form");
  $("#user-dialog-title").textContent = user ? "Edit user" : "New user";
  form.elements.name.value = user?.name ?? "";
  form.email.value = user?.email ?? "";
  form.role.value = user?.role ?? "Member";
  openForm(form, () => {
    const body = { name: form.elements.name.value, email: form.email.value, role: form.role.value.trim() || "Member" };
    if (!body.name.trim()) throw new Error("Enter the user's name.");
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(body.email.trim())) {
      throw new Error("Enter an email address like name@example.com.");
    }
    return user ? api("PUT", `/api/users/${user.id}`, body) : api("POST", "/api/users", body);
  }, user ? "User saved" : "User created");
}

/* Shows a form's dialog. The dialog stays open with a message if saving fails. */
function openForm(form, save, success) {
  const dialog = form.closest("dialog");
  const error = form.querySelector(".form-error");
  const submit = form.querySelector("[type=submit]");
  error.hidden = true;
  form.onsubmit = async (event) => {
    event.preventDefault();
    submit.disabled = true;
    try {
      await save();
      dialog.close();
      toast(success);
      await refresh();
    } catch (problem) {
      error.textContent = problem.message;
      error.hidden = false;
    } finally {
      submit.disabled = false;
    }
  };
  dialog.showModal();
}

function showView(name) {
  for (const button of document.querySelectorAll(".tabs button")) {
    const active = button.dataset.view === name;
    if (active) button.setAttribute("aria-current", "page"); else button.removeAttribute("aria-current");
    $(`#view-${button.dataset.view}`).hidden = !active;
  }
}

/* ---------- Start ---------- */

document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));
document.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
$("#new-task").addEventListener("click", () => openTask(null));
$("#new-user").addEventListener("click", () => openUser(null));
$("#filter-user").addEventListener("change", renderTasks);

fetch("version.json").then((r) => r.json()).then((v) => { state.uiVersion = v.version; }).catch(() => {}).finally(refresh);
