"use strict";
const $ = id => document.getElementById(id);
let last = null, dragging = false, rateBusy = false, previousSignature = "";

async function send(action, extra = {}) {
  try {
    const response = await fetch("action", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(Object.assign({action}, extra))
    });
    if (!response.ok) throw new Error(await response.text());
    $("err").style.display = "none";
  } catch (error) {
    $("err").textContent = String(error);
    $("err").style.display = "block";
  }
}
const clock = value => {
  const seconds = Math.max(0, Math.floor(Number(value) || 0));
  return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
};
function node(tag, className, content) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (content !== undefined) item.textContent = String(content);
  return item;
}
function makeButton(label, title, action, index, stage) {
  const button = node("button", stage ? "stage" : "select", label);
  button.type = "button";
  button.title = title;
  button.dataset.action = action;
  button.dataset.index = String(index);
  if (stage) button.dataset.stage = stage;
  return button;
}
function renderSteps(state) {
  const list = $("list");
  list.replaceChildren();
  const phases = ["TOOL", "SELECT", "OPERATE", "PARAMETER", "WHY"];
  (state.steps || []).forEach((step, index) => {
    const isActive = state.index === index;
    const follow = step.follow !== false;
    const row = node("div", "step" + (isActive ? " active" : "") + (follow ? "" : " skipped"));
    row.appendChild(node("div", "number", String(index + 1).padStart(2, "0")));
    const body = node("div");
    body.appendChild(makeButton(step.title || "Operation", "Jump directly to this operation", "STEP", index));
    body.appendChild(node("div", "meta", (step.tool || step.operator || "Blender operation") +
                                    " · " + Number(step.duration || 0).toFixed(0) + "s"));
    const bottom = node("div", "step-bottom");
    phases.forEach(phase => {
      const button = makeButton(phase === "PARAMETER" ? "PARAM" : phase,
        "Jump to " + phase.toLowerCase() + " in this operation", "PHASE", index, phase);
      if (isActive && state.stage === phase) button.classList.add("active");
      bottom.appendChild(button);
    });
    const checkLabel = node("label", "skip");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = follow;
    checkbox.dataset.action = "INCLUDE";
    checkbox.dataset.index = String(index);
    checkLabel.append(checkbox, document.createTextNode(" Follow"));
    bottom.appendChild(checkLabel);
    body.appendChild(bottom);
    row.appendChild(body);
    list.appendChild(row);
  });
}
function render(state) {
  last = state;
  $("status").textContent = state.error || state.status || "";
  $("status").classList.toggle("error", Boolean(state.error));
  $("play").textContent = state.playing ? "❚❚" : "▶";
  $("clock").textContent = clock(state.elapsed) + " / " + clock(state.total);
  if (!dragging) {
    $("seek").value = state.total > 0 ? Math.round(1000 * state.elapsed / state.total) : 0;
  }
  if (!rateBusy) {
    $("speed").value = state.speed || 1;
    $("speedLabel").textContent = (state.speed || 1) + "×";
  }
  $("lessonName").textContent = (state.title || "Design steps") +
    " · " + (state.steps || []).length + " operations";
  const signature = JSON.stringify([state.steps, state.index, state.stage]);
  if (signature !== previousSignature) {
    previousSignature = signature;
    renderSteps(state);
  }
  for (const id of ["previous", "next", "repeat", "restart", "explore"]) {
    $(id).disabled = !state.ready;
  }
}
async function refresh() {
  try {
    const response = await fetch("state", {cache: "no-store"});
    if (!response.ok) throw new Error("Blender player service unreachable");
    render(await response.json());
  } catch (error) {
    $("status").textContent = "Disconnected · " + error.message;
    $("status").classList.add("error");
  }
}
$("previous").onclick = () => send("PREVIOUS");
$("next").onclick = () => send("NEXT");
$("repeat").onclick = () => send("REPEAT");
$("restart").onclick = () => send("RESTART");
$("play").onclick = () => send(last && last.playing ? "PAUSE" : "PLAY");
$("explore").onclick = () => send("EXPLORE");
$("frame").onclick = () => send("FRAME");
$("all").onclick = () => send("ALL");
$("none").onclick = () => send("NONE");
$("list").addEventListener("click", event => {
  const button = event.target.closest("button[data-action]");
  if (button) send(button.dataset.action, {
    index: Number(button.dataset.index),
    stage: button.dataset.stage
  });
});
$("list").addEventListener("change", event => {
  const checkbox = event.target;
  if (checkbox.matches('input[data-action="INCLUDE"]')) {
    send("INCLUDE", {index: Number(checkbox.dataset.index), value: checkbox.checked});
  }
});
$("seek").addEventListener("pointerdown", () => dragging = true);
$("seek").addEventListener("pointerup", () => dragging = false);
$("seek").addEventListener("change", () => {
  send("SEEK", {value: Number($("seek").value) / 1000});
  dragging = false;
});
$("speed").addEventListener("input", () => {
  $("speedLabel").textContent = $("speed").value + "×";
  rateBusy = true;
});
$("speed").addEventListener("change", () => {
  send("SPEED", {value: Number($("speed").value)});
  rateBusy = false;
});
$("import").onclick = () => $("file").click();
$("file").addEventListener("change", async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    if (file.size > 1500000) throw new Error("Lesson file too large");
    await send("IMPORT", {lesson: JSON.parse(await file.text())});
  } catch (error) {
    $("err").textContent = String(error);
    $("err").style.display = "block";
  }
  event.target.value = "";
});
refresh();
setInterval(refresh, 180);
