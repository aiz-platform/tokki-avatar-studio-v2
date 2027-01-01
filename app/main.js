'use strict';
// Avatar Studio's window: starts the studio server from the app's own Python, shows it, stops it (with every job it
// started) when the window closes. A packaged app signs in with a company Google account first (the gate decides; the
// server starts only after it). The plain parts are in lib.js, auth.js and gate.js (node --test test/*.test.js).
const { app, BrowserWindow, dialog, Menu, ipcMain, net, safeStorage, session, shell } = require('electron');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');
const { pathToFileURL } = require('url');
const { spawn } = require('child_process');
const lib = require('./lib');
const auth = require('./auth');
const { createGate } = require('./gate');
const pageScript = require('./page_script');

const DEV = !app.isPackaged;  // `npm start` runs from the repository's .venv and sources, the .dmg's app from its own copy
// a packaged app asks for the sign-in unless its build flags (build-flags.json inside the app, written by `build.sh --no-login`)
// say login is false; no environment variable turns it off. A dev run asks only with AVATAR_APP_LOGIN=1.
const LOGIN = auth.loginRequired(
  app.isPackaged, process.env, app.isPackaged ? auth.readBuildFlags(path.join(__dirname, 'build-flags.json')) : null,
);
const REPO = path.resolve(__dirname, '..');
const HOME = os.homedir();
const PAGES = path.join(__dirname, 'pages');

// (started by the studio server to draw a check's pictures, not by the user: nothing below is for it)
const toRun = pageScript.asked(process.argv);
if (toRun) {
  pageScript.run(toRun, path.join(DEV ? REPO : path.join(process.resourcesPath, 'studio'), 'tools', 'pose_rig_lab'));
  return;
}

// version.json {"version": "<YYYYMMDD>-<git short hash>"}: written by the build
function builtAs() {
  if (DEV) return 'dev';
  try {
    const { version } = JSON.parse(fs.readFileSync(path.join(__dirname, 'version.json'), 'utf8'));
    if (typeof version === 'string' && version) return version;
  } catch (e) { /* none: the build did not write it */ }
  return 'unknown';
}
const VERSION = builtAs();
const NAME = lib.APP_NAME;

const READY_TIMEOUT_MS = 60000;
const READY_POLL_MS = 200;
const LOG_ROTATE_BYTES = 10 * 1024 * 1024;

// Where it writes: the app's folders (spec section 5), dev's own under app/build so a dev run never touches the
// designers' work.
const DEV_BUILD = path.join(__dirname, 'build');
const LOG_DIR = DEV ? path.join(DEV_BUILD, 'dev-logs') : path.join(HOME, 'Library', 'Logs', NAME);
const LOG_FILE = path.join(LOG_DIR, 'server.log');
const PID_FILE = path.join(LOG_DIR, 'server.pid');  // the running server's pid: what a crashed run of the app left is found by it

// Electron's own state (Chromium's caches, ...) in a folder of its own: by default it would be the data folder itself,
// the designers' work, and deleting that folder now removes everything.
app.setName(NAME);
app.setPath('userData', DEV ? path.join(DEV_BUILD, 'dev-electron') : path.join(lib.dataDir(HOME), 'electron'));

function serverEnvironment() {
  const env = lib.serverEnv(HOME, process.env, VERSION, DEV ? [process.execPath, __dirname] : [process.execPath]);
  env.AVATAR_USER = account;
  if (DEV) {
    env.AVATAR_DATA_DIR = path.join(DEV_BUILD, 'dev-data');
    env.AVATAR_OUTPUT_DIR = path.join(DEV_BUILD, 'dev-exports');
  }
  return env;
}

let account = '';  // the id of the account signed in (its email up to the @): the author of a memo (AVATAR_USER)
// what a sign-in or the check of a saved one gave, its account remembered for the server started next
function withAccount(got) {
  if (got && got.email) account = got.email.split('@')[0];
  return got;
}

let win = null;
let guide = null;  // the user guide's window (openGuide)
let examples = null;  // 「요청 예시」's window (openExamples)
let server = null;      // the running one: {child, port, gone}; null while none runs or when it is being stopped
let quitting = false;
let restarting = false;
let pendingStop = null; // the kill of the server's group that is under way
let quitStep = 'running';  // 'running' -> 'stopping' (killing the server tree) -> 'stopped' (quit goes on)
let gate = null;        // the sign-in flow (gate.js): the only way to start the server (startServer), or to restart it (restartServer)

function appendLog(text) {
  try {
    fs.mkdirSync(LOG_DIR, { recursive: true });
    fs.appendFileSync(LOG_FILE, text);
  } catch (e) { /* the log is for reading: not a reason to stop */ }
}

function rotateLog() {  // (a log that grows for months: the last one stays as server.log.1)
  try {
    fs.mkdirSync(LOG_DIR, { recursive: true });
    if (fs.statSync(LOG_FILE).size > LOG_ROTATE_BYTES) fs.renameSync(LOG_FILE, `${LOG_FILE}.1`);
  } catch (e) { /* no log yet */ }
}

function showPage(name, query) {
  if (!win || win.isDestroyed()) return;
  win.loadFile(path.join(PAGES, `${name}.html`), query ? { query } : undefined).catch(() => { /* the window went away */ });
}

function showStopped(reason) {
  showPage('stopped', { log: LOG_FILE, reason });
}

function probe(port) {  // whether the server answers /viewer.html
  return new Promise((resolve) => {
    const req = http.get({ host: '127.0.0.1', port, path: '/viewer.html', timeout: 1000 }, (res) => {
      res.resume();
      resolve(res.statusCode < 500);
    });
    req.on('timeout', () => req.destroy());
    req.on('error', () => resolve(false));
  });
}

async function waitForServer(entry) {
  const deadline = Date.now() + READY_TIMEOUT_MS;
  while (Date.now() < deadline) {
    if (server !== entry || entry.gone) return false;
    if (await probe(entry.port)) return true;
    await new Promise((resolve) => setTimeout(resolve, READY_POLL_MS));
  }
  return false;
}

function stopServer() {
  if (pendingStop) return pendingStop;
  const entry = server;
  if (!entry) return Promise.resolve();
  server = null;  // (first: the exit it causes is not a stop to tell about)
  pendingStop = (async () => {
    if (!entry.child.pid) return;
    try {
      await lib.killTree(entry.child.pid);
      lib.removePidFile(PID_FILE, entry.child.pid);
    } catch (e) {
      appendLog(`[shell] stopping the server failed: ${e.message}\n`);
    }
  })().finally(() => { pendingStop = null; });
  return pendingStop;
}

// A server an earlier run of the app left (it crashed or was force-quit) is ended first: this one takes a port of its
// own, so the server's same-port guard would not, and two servers would write one data folder. A failure (a pid file
// that cannot be removed) is logged and the start goes on: it must not keep every start from the studio.
async function endOrphan() {
  const pid = await lib.reapOrphanOrLog(PID_FILE, appendLog);
  if (pid !== null) appendLog(`[shell ${new Date().toISOString()}] ended the server (pid ${pid}) an earlier run left\n`);
}

// Starts a server and shows the studio when it answers. Never rejects: what goes wrong is shown on the stopped page.
async function startServer() {
  try {
    await launchServer();
  } catch (e) {
    appendLog(`[shell] could not start the server: ${e && e.stack ? e.stack : e}\n`);
    showStopped(`서버를 실행하지 못했습니다 (${(e && (e.code || e.message)) || e})`);
  }
}

async function launchServer() {
  showPage('starting');
  const cmd = lib.pythonCommand(process.resourcesPath, DEV, REPO);
  await endOrphan();
  const port = await lib.freePort();
  if (quitting) return;
  rotateLog();
  let child;
  try {
    // detached: the server leads its own process group, which is how stopping it takes its jobs and `claude -p` too
    const log = fs.openSync(LOG_FILE, 'a');
    appendLog(`\n[shell ${new Date().toISOString()}] app ${VERSION}: ${cmd.python} ${cmd.script} --port ${port}\n`);
    try {
      child = spawn(cmd.python, [cmd.script, '--port', String(port)], {
        cwd: cmd.cwd, env: serverEnvironment(), detached: true, stdio: ['ignore', log, log],
      });
    } finally {
      fs.closeSync(log);
    }
  } catch (e) {
    appendLog(`[shell] could not start the server: ${e.message}\n`);
    showStopped(`서버를 실행하지 못했습니다 (${e.code || e.message})`);
    return;
  }
  const entry = { child, port, gone: false };
  server = entry;
  try {
    if (child.pid) lib.writePidFile(PID_FILE, child.pid);
  } catch (e) {
    appendLog(`[shell] could not write ${PID_FILE}: ${e.message}\n`);
  }
  child.once('error', (e) => {  // (no such Python, not allowed to run it)
    entry.gone = true;
    appendLog(`[shell] could not start the server: ${e.message}\n`);
    if (server !== entry) return;
    server = null;
    showStopped(`서버를 실행하지 못했습니다 (${e.code || e.message})`);
  });
  // The server re-runs itself with os.execv on a catalog switch: same process, no exit here, so a switch passes unseen.
  child.once('exit', (code, signal) => {
    entry.gone = true;
    appendLog(`[shell ${new Date().toISOString()}] the server exited (code ${code}, signal ${signal})\n`);
    if (server !== entry) return;  // (stopped by the app: restart, quit)
    server = null;
    lib.killTree(child.pid)  // (jobs it left running)
      .catch(() => { /* nothing left of its group */ })
      .finally(() => lib.removePidFile(PID_FILE, child.pid));
    if (!quitting) showStopped(signal ? `서버가 종료되었습니다 (신호 ${signal})` : `서버가 종료되었습니다 (종료 코드 ${code})`);
  });
  if (await waitForServer(entry)) {
    if (server === entry && win && !win.isDestroyed()) win.loadURL(`http://127.0.0.1:${port}/viewer.html`).catch(() => { /* the window went away */ });
  } else if (server === entry) {  // (it did not answer in time and is still there)
    appendLog(`[shell] the server did not answer within ${READY_TIMEOUT_MS / 1000} s\n`);
    await stopServer();
    showStopped(`${READY_TIMEOUT_MS / 1000}초 안에 서버가 응답하지 않았습니다`);
  }
}

async function restartServer() {
  if (restarting) return;
  restarting = true;
  try {
    await stopServer();
    await startServer();
  } catch (e) {  // (neither rejects: kept so that a restart never leaves the window on the starting page)
    appendLog(`[shell] restart failed: ${e && e.stack ? e.stack : e}\n`);
    showStopped(`서버를 다시 시작하지 못했습니다 (${(e && (e.code || e.message)) || e})`);
  } finally {
    restarting = false;
  }
}

// One line in server.log for what the sign-in did: a result code from gate.js or auth.js, never a token, an email or an error text.
function logAuth(line) {
  appendLog(`[auth ${new Date().toISOString()}] ${line}\n`);
}

// (not awaited: the sign-out comes whether the button was pressed or not)
function showExpiring() {
  if (!win || win.isDestroyed()) return;
  dialog.showMessageBox(win, {
    type: 'warning',
    message: '10분 뒤 자동으로 로그아웃됩니다',
    detail: '로그인하고 하루가 지나면 로그아웃됩니다. 하던 작업을 저장하세요. 로그아웃하면 돌고 있는 작업은 멈춥니다.',
    buttons: ['확인'],
  }).catch(() => { /* the window went away */ });
}

// Google's requests go through Chromium's network stack, which uses the system proxy and the Keychain's trust store; Node's fetch does not.
const electronFetch = (url, init) => net.fetch(url, init);

// The sign-in flow in front of the studio server. Only a run that asks for the sign-in (LOGIN) has the settings, the saved
// sign-in and the requests to Google; otherwise `required: false` starts the server as before and never calls the stand-ins.
function createStartGate() {
  const show = {
    starting: () => showPage('starting'),
    login: (q) => showPage('login', q),
    expiring: showExpiring,
    stopped: showStopped,
  };
  const now = () => Date.now();
  if (!LOGIN) {
    const unused = () => { throw new Error('no sign-in is asked for'); };
    return createGate({
      required: false, loadConfig: unused, store: { save: unused, clear: unused }, check: unused, loginWithBrowser: unused,
      startServer, stopServer, restartServer, show, log: logAuth,
    });
  }
  const store = auth.createStore({ file: path.join(app.getPath('userData'), 'auth.json'), safeStorage });
  return createGate({
    required: true,
    loadConfig: () => auth.loadConfig(path.join(__dirname, 'auth.config.json')),
    store,
    check: async (config) => withAccount(await auth.startupCheck({ config, store, fetch: electronFetch, now, log: logAuth })),
    loginWithBrowser: async (config) => withAccount(await auth.loginWithBrowser({ config, openBrowser: (url) => shell.openExternal(url), fetch: electronFetch, now })),
    startServer, stopServer, restartServer, show, now, sessionMs: auth.SESSION_MS, log: logAuth,
  });
}

function openOutside(url) {
  if (lib.isOpenableUrl(url)) shell.openExternal(url);
}

// The user guide in a window of its own, one at most: from the file, so it opens with the server stopped too.
// A window that only shows a page of ours: its links open in the browser. `closed`: when it goes away.
function pageWindow(options, closed) {
  const page = new BrowserWindow({ ...options, webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true } });
  page.on('closed', closed);
  page.webContents.setWindowOpenHandler(({ url }) => {
    openOutside(url);
    return { action: 'deny' };
  });
  page.webContents.on('will-navigate', (event, url) => {
    event.preventDefault();
    openOutside(url);
  });
  return page;
}

function bringUp(page) {
  if (page.isMinimized()) page.restore();
  page.focus();
}

function openGuide() {
  if (guide) {
    bringUp(guide);
    return;
  }
  guide = pageWindow({ width: 1100, height: 800, title: '도움말' }, () => { guide = null; });
  guide.loadFile(path.join(lib.pythonCommand(process.resourcesPath, DEV, REPO).cwd, 'catalog', 'guide.html'))
    .catch(() => { /* the window went away */ });
}

// 「요청 예시」: from the server, not the file: a sentence picked there goes to the studio's page (a BroadcastChannel, the same origin)
function openExamples(url) {
  if (examples) bringUp(examples);
  else examples = pageWindow({ width: 940, height: 860, title: '요청 예시' }, () => { examples = null; });
  examples.loadURL(url).catch(() => { /* the window went away */ });
}

function createWindow() {
  win = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 960,
    minHeight: 600,
    show: false,
    title: NAME,
    backgroundColor: '#f6f6f4',
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      preload: path.join(__dirname, 'preload.js'),
      additionalArguments: LOGIN ? ['--avatar-login'] : [],  // (preload.js: the studio's 「로그아웃」)
    },
  });
  win.once('ready-to-show', () => win.show());
  win.on('closed', () => {
    win = null;
    if (guide) guide.close();  // (left open, the app would not quit)
    if (examples) examples.close();
  });
  const contents = win.webContents;
  // The window shows this server's pages and the app's own; any other address opens in the browser.
  const studioUrl = (url) => lib.isStudioUrl(url, server ? server.port : -1);
  contents.setWindowOpenHandler(({ url }) => {
    if (lib.isGuideUrl(url, server ? server.port : -1)) openGuide();
    else if (lib.isExamplesUrl(url, server ? server.port : -1)) openExamples(url);
    else openOutside(url);
    return { action: 'deny' };
  });
  contents.on('will-navigate', (event, url) => {
    if (studioUrl(url)) return;
    event.preventDefault();
    openOutside(url);
  });
  contents.on('will-redirect', (event, url) => {
    if (studioUrl(url)) return;
    event.preventDefault();
    openOutside(url);
  });
}

function buildMenu() {
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    {
      label: app.name,
      submenu: [
        { role: 'about', label: `${NAME} 정보` },
        { type: 'separator' },
        { role: 'hide' },
        { role: 'hideOthers' },
        { role: 'unhide' },
        { type: 'separator' },
        ...(LOGIN ? [{ label: '로그아웃', click: () => { if (gate) gate.logout(); } }, { type: 'separator' }] : []),
        { role: 'quit' },
      ],
    },
    { role: 'editMenu' },
    { role: 'viewMenu' },
    { role: 'windowMenu' },
    { role: 'help', label: '도움말', submenu: [{ label: '도움말', click: openGuide }] },
  ]));
  // (the same text as the build number too: macOS shows one version, not "1 (1)", when they are alike)
  app.setAboutPanelOptions({ applicationName: NAME, applicationVersion: VERSION, version: VERSION });
}

// A save window for what the page downloads (a set file): ~/Downloads/<the name the page gave> to start from.
function askWhereToSaveDownloads() {
  session.defaultSession.on('will-download', (event, item) => {
    const name = path.basename(item.getFilename() || 'download');
    item.setSaveDialogOptions({ defaultPath: path.join(app.getPath('downloads'), name) });
  });
}

// Only the app's own 「stopped」 page may ask for a restart (not a page of the studio).
ipcMain.on('shell:restart', (event) => {
  const from = (event.senderFrame && event.senderFrame.url) || '';
  if (!from.startsWith(pathToFileURL(path.join(PAGES, 'stopped.html')).href)) return;
  if (gate) gate.restart();
});

// Only the app's own 「login」 page may ask for the sign-in (「구글로 로그인」).
ipcMain.on('shell:login', (event) => {
  if (!lib.isAppPage(event.senderFrame && event.senderFrame.url, PAGES, 'login.html')) return;
  if (gate) gate.login();
});

// Only the studio's own page may sign out (「로그아웃」 beside 도움말), not a frame inside it.
ipcMain.on('shell:logout', (event) => {
  const frame = event.senderFrame;
  if (!LOGIN || !frame || frame.parent || !lib.isStudioUrl(frame.url, server ? server.port : -1)) return;
  if (gate) gate.logout();
});

app.on('window-all-closed', () => app.quit());  // (on a Mac too: the window is the app)

app.on('before-quit', (event) => {
  quitting = true;
  if (quitStep === 'stopped' || (!server && !pendingStop)) return;
  event.preventDefault();  // (the server and its jobs go first, then the quit goes on)
  if (win && !win.isDestroyed()) win.hide();
  if (guide) guide.hide();
  if (quitStep === 'stopping') return;
  quitStep = 'stopping';
  stopServer().finally(() => {
    quitStep = 'stopped';
    app.quit();
  });
});

for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP']) {  // (the server is in its own group: it would not get these)
  process.on(signal, () => app.quit());
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (!win) return;
    if (win.isMinimized()) win.restore();
    win.focus();
  });
  app.whenReady().then(() => {
    buildMenu();
    askWhereToSaveDownloads();
    createWindow();
    gate = createStartGate();
    setInterval(() => gate.checkSession(), 60 * 1000);
    return gate.begin();
  }).catch((e) => {  // (the window, the menu or the gate's setup: gate.begin reports its own failures)
    appendLog(`[shell] ${e && e.stack ? e.stack : e}\n`);
    showStopped('스튜디오를 켜지 못했습니다');
  });
}
