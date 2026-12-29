'use strict';
// The app as what draws the 리깅 테스트 page for a check: `<app> --page-script outline_poses.js <its arguments>` runs that
// script of tools/pose_rig_lab (and tools/render_server.js, the 점검 tab's frames of v1 motions) as `node` does in a checkout, its Chrome being this app's own Chromium in a hidden window
// (the little of puppeteer-core those scripts use). The studio server asks for it (AVATAR_PAGE_RUNNER, app_paths.page_script):
// a Mac with the app needs neither Node nor Chrome, and the drawings are read by the same code. No window, no
// studio server, and nothing kept: only these scripts, by name.
const { app, BrowserWindow } = require('electron');
const fs = require('fs');
const Module = require('module');
const os = require('os');
const path = require('path');

const FLAG = '--page-script';
const SCRIPTS = ['outline_poses.js', 'combo_poses.js', 'motion_check_run.js', 'item_frames.js', '../render_server.js'];

/** [the script's name, its arguments] when the app was started to run one, else null. */
function asked(argv) {
  const at = argv.indexOf(FLAG);
  return at < 0 ? null : [argv[at + 1], argv.slice(at + 2)];
}

function browser(end) {
  return {
    async newPage() {
      const win = new BrowserWindow({
        show: false,
        webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, backgroundThrottling: false, partition: 'page-script' },
      });
      // (what render_server.js draws with: by the DevTools protocol, as puppeteer-core does; a window's own capture is at the screen's scale)
      let size = null;
      const cdp = (method, params) => {
        if (!win.webContents.debugger.isAttached()) win.webContents.debugger.attach('1.3');
        return win.webContents.debugger.sendCommand(method, params);
      };
      return {
        setContent: (html) => win.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(html)}`),
        addScriptTag: ({ path: file }) => win.webContents.executeJavaScript(`${fs.readFileSync(file, 'utf8')};0`),
        async setViewport({ width, height, deviceScaleFactor }) {
          const now = `${width} ${height} ${deviceScaleFactor}`;
          if (now !== size) await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile: false });
          size = now;
        },
        async screenshot({ path: file, clip }) {
          await cdp('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
          const { data } = await cdp('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, captureBeyondViewport: false, clip: { ...clip, scale: 1 } });
          fs.writeFileSync(file, Buffer.from(data, 'base64'));
        },
        on(what, tell) {  // ('pageerror')
          win.webContents.on('console-message', (e) => { if (e.level === 'error' && /^Uncaught/.test(e.message)) tell(new Error(e.message)); });
        },
        setDefaultTimeout() { /* (nothing here times out) */ },
        goto: (url) => win.loadURL(url),
        evaluate: (f, ...args) => win.webContents.executeJavaScript(`(${f})(...${JSON.stringify(args)})`),
      };
    },
    async close() {  // (then the app ends as a node script does, once what it wrote is out; a failure's process.exit(1) comes first)
      setTimeout(() => process.stdout.write('', () => end(0)), 0);
    },
  };
}

/** A folder of this process's own in `all`: three run at once for one drawing, and sharing one they broke each other's
 *  cache and now and then one crashed. Chromium writes a little there as it ends, so the next one takes the ended ones' away. */
function ownFolder(all) {
  fs.mkdirSync(all, { recursive: true });
  for (const pid of fs.readdirSync(all).filter((n) => /^\d+$/.test(n))) {
    try { process.kill(Number(pid), 0); } catch (e) {
      if (e.code === 'ESRCH') fs.rmSync(path.join(all, pid), { recursive: true, force: true, maxRetries: 2 });
    }
  }
  return path.join(all, String(process.pid));
}

function run([name, args], scripts) {
  if (!SCRIPTS.includes(name)) {
    console.error(`${FLAG}: ${SCRIPTS.join(', ')}`);
    app.exit(2);
    return;
  }
  app.setPath('userData', ownFolder(path.join(os.tmpdir(), 'avatar-page-script')));  // (not the running app's)
  app.setActivationPolicy('prohibited');  // (nothing in the Dock)
  app.on('window-all-closed', () => { /* (close() ends it) */ });
  let ended = false;
  const end = (code) => {  // (the first told counts: a script that failed is never taken for one that found nothing)
    if (ended) return;
    ended = true;
    app.exit(code);
  };
  process.exit = end;
  process.stdout.on('error', () => end(1));  // (the check that asked is gone: Electron would wait in an error dialog nobody sees)
  const load = Module._load;
  Module._load = function (id, ...more) {
    return id === 'puppeteer-core' ? { launch: async () => { await app.whenReady(); return browser(end); } } : load.call(this, id, ...more);
  };
  const script = path.join(scripts, name);
  process.argv = [process.execPath, script, ...args];
  require(script);
}

module.exports = { asked, ownFolder, run };
