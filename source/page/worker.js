// Runs the builder: Python (Pyodide) with the project's own files, away from the page itself.
let py, page;

const open64 = async (text, packed) => {
  const raw = atob(text), bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
  if (!packed) return bytes;
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
};

async function start(parts) {
  const text = async (name) => new TextDecoder().decode(await open64(parts[name], true));
  // Pyodide asks for its files by name; they are all in the page already.
  const files = {
    "pyodide.asm.wasm": ["application/wasm", await open64(parts["pyodide.asm.wasm"], true)],
    "python_stdlib.zip": ["application/zip", await open64(parts["python_stdlib.zip"], false)],
    "pyodide-lock.json": ["application/json", await open64(parts["pyodide-lock.json"], true)],
  };
  self.fetch = async (what) => {
    const name = String(what.url || what).split("/").pop().split("?")[0];
    if (!files[name]) throw new Error("not in the page: " + name);
    return new Response(files[name][1], { headers: { "Content-Type": files[name][0] } });
  };
  (0, eval)(await text("pyodide.js"));
  (0, eval)(await text("pyodide.asm.js") + "\n;globalThis._createPyodideModule = _createPyodideModule;");
  py = await self.loadPyodide({ indexURL: "https://in.the.page/" });
  py.unpackArchive(await open64(parts["builder.zip"], false), "zip", { extractDir: "/builder" });
  py.FS.mkdir("/patches");
  py.runPython("import sys; sys.path.insert(0, '/builder')");
  page = py.pyimport("webpage");
}

const plain = (e) => {               // the words of a ValueError are meant for the player
  const last = String(e.message || e).trim().split("\n").pop();
  const m = /^ValueError: (.*)/.exec(last);
  return { error: m ? m[1] : "Something went wrong inside the builder.", details: String(e.message || e) };
};

let game = null;
const jobs = {
  async start({ parts }) {
    await start(parts);
    return { files: page.wanted().toJs(), whole: page.WHOLE };
  },
  identify({ name, data }) {
    const found = page.identify(py.toPy(new Uint8Array(data)).tobytes(), name);
    const out = [];
    for (const one of found) {
      const kind = one.get("kind");
      if (kind === "game") { game?.destroy(); game = one.get("data"); }
      if (kind === "patch") py.FS.writeFile("/patches/" + one.get("name"), one.get("data").toJs());
      out.push({ name: one.get("name"), kind, note: one.get("note"), error: one.get("error") });
    }
    found.destroy();
    return { found: out, patched: page.patches() };
  },
  build() {
    const rom = page.make(game, (done, what) => postMessage({ tell: { done, what } }));
    const bytes = rom.toJs();
    rom.destroy();
    return { rom: bytes };
  },
};

let line = Promise.resolve();        // one thing at a time
onmessage = ({ data: { id, job, ...rest } }) => {
  line = line.then(async () => {
    try { postMessage({ id, ...(await jobs[job](rest)) }); }
    catch (e) { postMessage({ id, ...plain(e) }); }
  });
};
