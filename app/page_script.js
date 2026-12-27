'use strict';
// The app as what draws the 리깅 테스트 page for a check: `<app> --page-script outline_poses.js <its arguments>` runs that
// script of tools/pose_rig_lab as `node` does in a checkout, its Chrome being this app's own Chromium in a hidden window
// (the little of puppeteer-core those scripts use). The studio server asks for it (AVATAR_PAGE_RUNNER, app_paths.page_script):
// a Mac with the app needs neither Node nor Chrome, and the drawings are read by the same code. No window, no sign-in, no
// studio server, and nothing kept: only these scripts, by name.
const { app, BrowserWindow } = require('electron');
const Module = require('module');
const os = require('os');
const path = require('path');

const FLAG = '--page-script';
const SCRIPTS = ['outline_poses.js', 'combo_poses.js', 'motion_check_run.js'];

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
      return {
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

function run([name, args], scripts) {
  if (!SCRIPTS.includes(name)) {
    console.error(`${FLAG}: ${SCRIPTS.join(', ')}`);
    app.exit(2);
    return;
  }
  app.setPath('userData', path.join(os.tmpdir(), 'avatar-page-script'));  // (not the running app's; one folder: Chromium writes a little there as it ends)
  app.setActivationPolicy('prohibited');  // (nothing in the Dock)
  app.on('window-all-closed', () => { /* (close() ends it) */ });
  let ended = false;
  const end = (code) => {  // (the first told counts: a script that failed is never taken for one that found nothing)
    if (ended) return;
    ended = true;
    app.exit(code);
  };
  process.exit = end;
  const load = Module._load;
  Module._load = function (id, ...more) {
    return id === 'puppeteer-core' ? { launch: async () => { await app.whenReady(); return browser(end); } } : load.call(this, id, ...more);
  };
  const script = path.join(scripts, name);
  process.argv = [process.execPath, script, ...args];
  require(script);
}

module.exports = { asked, run };
