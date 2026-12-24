"use strict";
const $ = (id) => document.getElementById(id);
const make = (tag, props = {}, ...inside) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...inside);
  return e;
};

const MD5 = "764d36fa8a2450834da5e8194281035a";
let game = null, trouble = "", other = [], files = [], whole = "", patched = false, patching = "";
let ready = false, broken = "", checking = 0, building = false, rom = null;

// --- the builder ------------------------------------------------------------------
const waiting = new Map();
let worker, next = 0;
function ask(job, rest = {}, move = []) {
  return new Promise((done) => {
    waiting.set(++next, done);
    worker.postMessage({ id: next, job, ...rest }, move);
  });
}
async function begin() {
  if (typeof WebAssembly !== "object" || typeof DecompressionStream !== "function") {
    broken = "This browser is too old for the builder. Use a current version of Chrome, Edge, Firefox or Safari.";
    return show();
  }
  try {
    worker = new Worker(URL.createObjectURL(new Blob([$("worker").textContent], { type: "text/javascript" })));
  } catch (e) {
    broken = "This browser doesn't let the page run the builder. Try Chrome, Edge or Firefox.";
    return show();
  }
  worker.onmessage = ({ data }) => {
    if (data.tell) return progress(data.tell.done, data.tell.what);
    const done = waiting.get(data.id);
    waiting.delete(data.id);
    done(data);
  };
  worker.onerror = (e) => { broken = "The builder stopped. Reload the page to try again."; console.error(e.message); building = false; show(); };
  const parts = {};
  for (const e of document.querySelectorAll("script[data-part]")) { parts[e.dataset.part] = e.textContent.trim(); e.remove(); }
  const answer = await ask("start", { parts });
  if (answer.error) { broken = "The builder couldn't start in this browser. Try another one."; console.error(answer.details); }
  ready = !answer.error;
  files = answer.files || [];
  whole = answer.whole;
  show();
}

// --- the game and the patch ----------------------------------------------------------
async function add(list) {
  if (building) return;
  other = []; trouble = "";
  list = [...list];
  checking += list.length;
  show();
  for (const f of list) {
    let answer;
    if (f.size > 32 << 20) answer = { error: "This file is too big to be the game." };
    else try {
      const data = await f.arrayBuffer();
      answer = await ask("identify", { name: f.name, data }, [data]);
    } catch (e) { answer = { error: "This file can't be read. If it's a folder, add the ROM in it instead." }; }
    for (const one of answer.found || [{ name: f.name, error: answer.error }]) {
      if (one.error) other.push([one.name, one.error]);
      else if (one.kind === "game") game = one;
    }
    patched = answer.patched ?? patched;
    checking--;
    stale();
  }
}
const got = new Set(), pause = (ms) => new Promise((done) => setTimeout(done, ms));
async function fetched(name, addresses) {
  const why = new Set();
  for (let turn = 0; turn < 4; turn++) {
    const address = addresses[turn % addresses.length];
    if (turn > 1) await pause(1500 * (turn - 1));
    try {
      const answer = await fetch(address, { signal: AbortSignal.timeout?.(20000) });
      if (answer.ok) return await answer.arrayBuffer();
      why.add(`${new URL(address).host} answered ${answer.status}`);
    } catch (e) { why.add(`${new URL(address).host} couldn't be reached`); }
    console.warn(name + ": " + [...why].pop());
  }
  throw new Error([...why].join(", "));
}
async function patch() {             // from the place where Redux's authors publish it; nothing is sent. What is here already stays
  patching = "";
  if (patched) return true;
  const left = files.filter(([name]) => !got.has(name));
  try {
    await Promise.all([1, 2, 3, 4].map(async () => {
      for (let one; (one = left.shift());) {
        const [name, addresses] = one, data = await fetched(name, addresses);
        ({ patched } = await ask("identify", { name, data }, [data]));
        got.add(name);
        progress(.02 * got.size / files.length, `Getting the Redux patch, ${got.size} of ${files.length}`);
      }
    }));
    if (!patched) { patching = "the files aren't the expected version"; got.clear(); }
  } catch (e) { patching = e.message; left.length = 0; }
  return patched;
}

// --- what is seen ---------------------------------------------------------------------
function stale() { rom = null; show(); }
function progress(done, what) {
  $("status").querySelector("strong").textContent = what;
  $("status").querySelector("i").style.width = Math.max(3, done * 100) + "%";
}
function say(title, small) {
  $("status").replaceChildren(make("strong", { textContent: title }), make("span", { className: "small", textContent: small || "" }));
}
function show() {
  $("slot").className = "slot" + (game ? " full" : "");
  $("state").replaceChildren(...(game ? [make("i", { className: "tick" }), game.note] : []));
  $("state").hidden = !game;
  $("remove").hidden = !game || building;
  $("pick").disabled = building;
  $("trouble").hidden = !other.length;
  $("trouble").replaceChildren(...other.map(([name, words]) => make("p", {}, make("b", { textContent: name }), ": " + words)));
  $("go").hidden = !!rom;
  $("save").hidden = !rom;
  $("go").disabled = !ready || building || checking > 0 || !game;
  if (building) return;
  if (broken) say("The builder can't run", broken);
  else if (rom) say("Your ROM is ready", "2 MB. Play it in a Game Boy Color emulator, or on a real one with a flash cartridge.");
  else if (trouble === "patch" && !patched) {
    say("The Redux patch couldn't be downloaded", "Reason: " + patching + ". Click Build ROM to try again, or ");
    $("status").lastChild.append(make("a", { href: whole, textContent: "download Redux as a zip" }), " and drop the zip on this page. You don't need to open it.");
  }
  else if (trouble && trouble !== "patch") say("The ROM couldn't be built", trouble);
  else if (checking > 0) say(ready ? "Checking your file" : "Getting the builder ready", "Your file is checked as soon as it is.");
  else if (!game) say("Add Zelda II to begin", ready ? "" : "The builder is getting ready in the meantime.");
  else if (!ready) say("Getting the builder ready", "This takes a few seconds.");
  else say("Ready to build", patched ? "The Redux patch is here too. This takes about half a minute." : "This takes about half a minute.");
}

$("go").onclick = async () => {
  building = true;
  trouble = "";
  show();
  $("status").replaceChildren(make("strong", { textContent: "Starting" }), make("div", { className: "bar" }, make("i")));
  if (!await patch()) trouble = "patch";
  else {
    const answer = await ask("build");
    if (answer.error) { trouble = answer.error; console.error(answer.details); }
    else rom = new Blob([answer.rom], { type: "application/octet-stream" });
  }
  building = false;
  show();
  (rom ? $("save") : $("go")).focus();
};
$("save").onclick = () => {
  const url = URL.createObjectURL(rom);
  make("a", { href: url, download: "project-scroller.gbc" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
};
$("pick").onclick = () => { $("file").value = ""; $("file").click(); };
$("remove").onclick = () => { game = null; stale(); $("pick").focus(); };
$("md5").append(MD5.slice(0, 16), make("wbr"), MD5.slice(16));
$("file").onchange = (e) => add(e.target.files);
let inside = 0;
addEventListener("dragenter", (e) => { e.preventDefault(); inside++; $("over").hidden = building; });
addEventListener("dragleave", () => { if (--inside <= 0) { inside = 0; $("over").hidden = true; } });
addEventListener("dragover", (e) => e.preventDefault());
addEventListener("drop", (e) => { e.preventDefault(); inside = 0; $("over").hidden = true; add(e.dataTransfer.files); });

show();
begin();
