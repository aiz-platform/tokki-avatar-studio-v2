// Avatar Studio: a Lottie from outside drawn as pictures, in a frame with no way out. Used by v1's maker (create.js; loaded by
// boot.js) and v2's (tools/pose_rig_lab/page.html loads it when a Lottie is attached).
"use strict";

  const LOTTIE_WEB = new URL("../vendor/lottie.min.js", document.currentScript.src).href;  // (the pages are in different folders)
  const SCENE_CHARS_MAX = 10 * 1024 * 1024;  // a scene's PNG as the frame sends it
  // A Lottie from outside (made elsewhere) is drawn with the vendored lottie-web, which is the full build: it evaluates a
  // property's expression (whatever is under `x`: a string, or a list it makes a string of) with eval, asks for an asset's file
  // and a font's by the URL the Lottie names, and merges `slots` over the assets and properties as it draws. Closing those
  // routes one by one does not end, so the scenes are drawn in a frame of their own with no way out (drawScenesInFrame), and
  // this copy, which the frame is given, is the second layer: `x` stays only as a number or a list of numbers (bezier handles are
  // `x` too); `assets` is a list whose assets each hold an embedded image or an empty one (`e: 1`, no `u`, no `t`; a precomp's too:
  // an image layer can name it); `fonts` is a list of fonts that name no file; there are no `slots`. A key the Lottie has not is
  // not added, so a Lottie of the studio's own is the same. The caller's Lottie is not changed
  const EMPTY_IMAGE = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1' height='1'/%3E";
  const isNumber = (n) => typeof n === "number";
  function lottieForScenes(data) {
    const copy = JSON.parse(JSON.stringify(data), (k, v) => (k === "x" && !(isNumber(v) || (Array.isArray(v) && v.every(isNumber))) ? undefined : v));
    if (!copy || typeof copy !== "object") return copy;
    if ("assets" in copy && !Array.isArray(copy.assets)) copy.assets = [];  // (lottie-web reads one that has a length and indexes)
    for (const a of Array.isArray(copy.assets) ? copy.assets : []) {
      if (!a || typeof a !== "object") continue;
      if (!(typeof a.p === "string" && /^data:image\//i.test(a.p))) a.p = EMPTY_IMAGE;
      a.e = 1;
      delete a.u;
      delete a.t;  // (a footage or a sequence is fetched by its path)
    }
    if ("fonts" in copy && !(copy.fonts && typeof copy.fonts === "object" && Array.isArray(copy.fonts.list))) copy.fonts = { list: [] };
    for (const f of copy.fonts?.list || []) {
      if (f && typeof f === "object") { f.fOrigin = "n"; f.origin = 0; delete f.fPath; }
    }
    delete copy.slots;  // (merged over an asset or a property after the cleaning above)
    return copy;
  }

  // The frame the scenes are drawn in. It is <iframe sandbox="allow-scripts"> with no allow-same-origin, so its origin is opaque:
  // it cannot read the studio's storage or page, and a request it sent to the studio would carry `Origin: null`, which the
  // maker's endpoints refuse. Its CSP lets it run its own inline script and draw, load nothing but data: and blob: (the Lottie's
  // images are embedded), connect nowhere, open no frames or forms. `unsafe-eval` is left out: lottie-web's one eval is the
  // expressions', which are off (and drawing needs none)
  const SCENE_CSP = "default-src 'none'; script-src 'unsafe-inline'; img-src data: blob:; font-src data:; style-src 'unsafe-inline'; " +
    "connect-src 'none'; base-uri 'none'; form-action 'none'";
  const SCENE_TIMEOUT_MS = 15000;  // a frame that has not said it is done by then is given up on, with the scenes it sent
  const PNG_URL = /^data:image\/png;base64,[A-Za-z0-9+/]+=*$/;
  // The frame's script (it runs there: the function is sent as text, so it uses nothing of this page). It tells the page it is
  // ready, takes the message {lottie, at, size, total}, draws each scene with lottie-web (svg, expressions off) -> an <img> ->
  // a white canvas -> PNG, and posts each back as {scene, data}, then {done: true}
  function sceneFrameScript() {
    "use strict";
    const send = (message) => parent.postMessage(message, "*");
    window.addEventListener("message", async (e) => {
      if (e.source !== parent || !e.data || !Array.isArray(e.data.at)) return;
      const { lottie: data, at, size: [pw, ph], total } = e.data;
      try {
        const box = document.createElement("div");
        box.style.cssText = `position:fixed;left:-99999px;top:0;width:${data.w}px;height:${data.h}px;overflow:hidden`;
        document.body.appendChild(box);
        const anim = window.lottie.loadAnimation({ container: box, renderer: "svg", loop: false, autoplay: false,
                                                   rendererSettings: { runExpressions: false }, animationData: data });
        if (!anim.isLoaded) await new Promise((resolve) => { anim.addEventListener("DOMLoaded", resolve); setTimeout(resolve, 3000); });
        for (let i = 0; i < at.length; i += 1) {
          try {
            anim.goToAndStop(Math.min(total - 1, Math.round(at[i] * total)), true);
            const svg = box.querySelector("svg").cloneNode(true);
            svg.removeAttribute("style");  // (100% of the box: the image has its own size)
            svg.setAttribute("width", String(pw));
            svg.setAttribute("height", String(ph));
            const src = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)], { type: "image/svg+xml;charset=utf-8" }));
            try {
              const img = new Image();
              await new Promise((resolve, reject) => { img.onload = resolve; img.onerror = () => reject(new Error("scene")); img.src = src; });
              const canvas = document.createElement("canvas");
              canvas.width = pw;
              canvas.height = ph;
              const ctx = canvas.getContext("2d");
              ctx.fillStyle = "#fff";  // (a transparent scene would be read on black)
              ctx.fillRect(0, 0, pw, ph);
              ctx.drawImage(img, 0, 0, pw, ph);
              send({ scene: i, data: canvas.toDataURL("image/png") });
            } finally { URL.revokeObjectURL(src); }
          } catch { /* this scene cannot be drawn: left out */ }
        }
      } catch { /* none can */ }
      send({ done: true });
    });
    send({ ready: typeof window.lottie === "object" });
  }
  // the text of the vendored lottie-web, asked of the studio once (the frame holds it inline: it may load nothing)
  let lottieSource = null;
  function lottieSourceText() {
    if (!lottieSource) {
      lottieSource = fetch(LOTTIE_WEB).then((res) => {
        if (!res.ok) throw new Error(res.statusText);
        return res.text();
      });
      lottieSource.catch(() => { lottieSource = null; });  // (asked again next time)
    }
    return lottieSource;
  }
  // The scenes of an already cleaned Lottie drawn in such a frame: [{index (in `at`), url (a PNG data URL)}] of those that came
  // before the frame said it was done or SCENE_TIMEOUT_MS passed. The page takes from the frame's window nothing but strings
  // that are PNG data URLs; the frame is removed in every case (`timeoutMs` is SCENE_TIMEOUT_MS; a test gives a short one)
  async function drawScenesInFrame(lottieData, at, pw, ph, total, timeoutMs = SCENE_TIMEOUT_MS) {
    const source = await lottieSourceText();
    if (source.includes("</script")) throw new Error("lottie-web holds a script end");
    const frame = document.createElement("iframe");
    frame.setAttribute("sandbox", "allow-scripts");
    frame.setAttribute("aria-hidden", "true");
    frame.style.cssText = "position:fixed;left:-99999px;top:0;width:1px;height:1px;border:0";
    frame.srcdoc = `<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${SCENE_CSP}">` +
      `</head><body><script>${source}</script><script>(${sceneFrameScript})()</script></body></html>`;
    const scenes = [];
    let finish;
    const finished = new Promise((resolve) => { finish = resolve; });
    const onMessage = (e) => {
      if (e.source !== frame.contentWindow || !e.data || typeof e.data !== "object") return;
      const m = e.data;
      if (m.ready === true) frame.contentWindow.postMessage({ lottie: lottieData, at, size: [pw, ph], total }, "*");
      else if (m.ready === false || m.done === true) finish();
      else if (Number.isInteger(m.scene) && m.scene >= 0 && m.scene < at.length && !scenes.some((s) => s.index === m.scene) &&
               typeof m.data === "string" && m.data.length <= SCENE_CHARS_MAX && PNG_URL.test(m.data)) {
        scenes.push({ index: m.scene, url: m.data });
      }
    };
    window.addEventListener("message", onMessage);
    const timer = setTimeout(finish, timeoutMs);
    document.body.appendChild(frame);
    try { await finished; } finally {
      clearTimeout(timer);
      window.removeEventListener("message", onMessage);
      frame.remove();
    }
    return scenes;
  }
