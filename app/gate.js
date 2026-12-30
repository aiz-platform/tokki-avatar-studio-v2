'use strict';
// The sign-in flow of the app: when the studio server starts (only after a sign-in that checked out), what the window shows
// meanwhile, and what a logout does. Everything it works with comes in as an argument, so this file needs neither Electron
// nor auth.js (test/gate.test.js loads it with fakes).

// What the window says when the app stops. Fixed text: the error that caused it can hold an email, a token or a path.
const CONFIG_MESSAGE = '로그인 설정을 읽지 못했습니다';
const UNKNOWN_MESSAGE = '로그인을 확인하지 못했습니다';

// How long before the sign-out by itself the window says so: time to save the work.
const WARN_MS = 10 * 60 * 1000;

// Whether what the browser sign-in resolved is a whole sign-in: two non-empty strings and a finite time.
function isSignIn(value) {
  return (
    typeof value === 'object' && value !== null &&
    typeof value.refreshToken === 'string' && value.refreshToken !== '' &&
    typeof value.email === 'string' && value.email !== '' &&
    Number.isFinite(value.verifiedAt)
  );
}

/**
 * The sign-in flow. `required` is decided by the caller (a packaged app always asks); with `required: true` the server
 * starts only after `check` says `ok` or a login succeeds. Given:
 *   loadConfig()              the settings, or throws
 *   store                     { save({ refreshToken, email, signedInAt }), clear() } (`clear` may throw)
 *   check(config)             resolves { state: 'ok', email, signedInAt } | { state: 'login', reason }
 *   loginWithBrowser(config)  resolves { refreshToken, email, verifiedAt }, or rejects with an AuthError (`name`, `code`)
 *   startServer / stopServer / restartServer   the studio server's own functions
 *   show                      { starting(), login({ reason?, error? }), expiring(), stopped(message) }: what the window shows
 *   now(), sessionMs          the clock (ms) and how long a sign-in counts
 *   log(line)                 result codes only: never an email, a token, an error message or a path
 * The methods never reject: an unexpected error is logged as a code and shown with a fixed message (`logout` goes on
 * to the login page when the server cannot be stopped or the saved sign-in cannot be removed, and logs a code for each).
 * `begin`, `login`, `restart` (when it restarts the server) and `logout` run one at a time: a call made while another runs
 * is ignored (logged as `gate: <method> ignored`), so a restart cannot bring the server back after a logout, nor the
 * other way round.
 */
function createGate({ required, loadConfig, store, check, loginWithBrowser, startServer, stopServer, restartServer, show, now, sessionMs, log = () => {} }) {
  // Not `if (!required)`: a missing value must not skip the sign-in.
  if (typeof required !== 'boolean') throw new TypeError('createGate needs `required` to be true or false.');

  let signedIn = false;  // a check or a login said ok, and no logout since
  let signedInAt = 0;    // when that sign-in was made (ms)
  let warnedAt = null;   // when the window said the sign-out is near; null: not yet
  let busy = false;      // a begin or a login runs

  // A log line that cannot make a method reject.
  function say(line) {
    try {
      log(line);
    } catch {
      // (the log is not worth stopping for)
    }
  }

  // A call made while a begin, login, restart or logout runs: it does nothing (the server's state changes one at a time).
  function ignored(method) {
    say(`gate: ${method} ignored`);
  }

  // Where an unexpected error ends: its code in the log, a fixed message in the window.
  function fail(method, message = UNKNOWN_MESSAGE) {
    say(`gate: ${method} failed`);
    try {
      show.stopped(message);
    } catch {
      say('gate: show failed');
    }
  }

  function remember(time) {
    signedIn = true;
    signedInAt = time;
    warnedAt = null;
  }

  /** Starts the server: at once when no sign-in is required, else after the saved sign-in checks out. */
  async function begin() {
    if (busy) return ignored('begin');
    busy = true;
    try {
      if (!required) {
        await startServer();
        return;
      }
      show.starting();
      let config;
      try {
        config = loadConfig();
      } catch {
        fail('begin', CONFIG_MESSAGE);
        return;
      }
      const result = await check(config);
      const state = result && result.state;
      if (state === 'ok') {
        remember(result.signedInAt);
        await startServer();
        say('gate: begin ok');
      } else if (state === 'login') {
        say('gate: begin login');
        show.login({ reason: result.reason });
      } else {
        fail('begin');
      }
    } catch {
      fail('begin');
    } finally {
      busy = false;
    }
  }

  /** Signs in in the browser, saves the sign-in and starts the server. */
  async function login() {
    if (busy) return ignored('login');
    busy = true;
    try {
      let config;
      try {
        config = loadConfig();
      } catch {
        fail('login', CONFIG_MESSAGE);
        return;
      }
      let signIn;
      try {
        signIn = await loginWithBrowser(config);
      } catch (err) {
        if (err && err.name === 'AuthError') {
          say(`gate: login failed ${err.code}`);
          show.login({ error: err.code });
          return;
        }
        throw err;
      }
      if (!isSignIn(signIn)) {
        // Not what the browser sign-in promises: nothing to save, and no reason to think the person is signed in.
        fail('login');
        return;
      }
      const { refreshToken, email, verifiedAt } = signIn;
      try {
        store.save({ refreshToken, email, signedInAt: verifiedAt });
      } catch {
        // Not saved: the server starts all the same, and the next launch asks for a sign-in again.
        say('gate: save failed');
      }
      remember(verifiedAt);
      show.starting();
      await startServer();
      say('gate: login ok');
    } catch {
      fail('login');
    } finally {
      busy = false;
    }
  }

  /**
   * Stops the server, forgets the saved sign-in and shows the login page. A server that cannot be stopped does not keep
   * the saved sign-in. Ignored while another call runs: a login that ends after the logout would sign the person in again,
   * a restart would start the server again. `reason` is what the login page says about it.
   */
  async function logout(reason) {
    if (busy) return ignored('logout');
    busy = true;
    try {
      try {
        await stopServer();
      } catch {
        say('gate: stop failed');
      }
      try {
        store.clear();
      } catch {
        say('gate: clear failed');
      }
      signedIn = false;
      show.login(reason ? { reason } : {});
      say(reason ? `gate: logout ${reason}` : 'gate: logout');
    } catch {
      fail('logout');
    } finally {
      busy = false;
    }
  }

  /**
   * Signs out when the sign-in is `sessionMs` old. To be called every minute or so (a timer for the whole day would stand still
   * while the Mac sleeps). The window says so WARN_MS before; a Mac that slept through that gets the warning first and the
   * sign-out WARN_MS after it, so unsaved work is never lost without a word.
   */
  async function checkSession() {
    if (!signedIn || busy) return;
    try {
      const current = now();
      const left = sessionMs - Math.abs(current - signedInAt);
      if (left > WARN_MS) return;
      if (warnedAt === null) {
        warnedAt = current;
        show.expiring();
      } else if (left <= 0 && Math.abs(current - warnedAt) >= WARN_MS) {
        await logout('expired');
      }
    } catch {
      say('gate: session check failed');
    }
  }

  /** Restarts the server; the sign-in is checked first when there was none yet. */
  async function restart() {
    // Not signed in yet: the begin takes the running flag (not taken twice here).
    if (required && !signedIn) return begin();
    if (busy) return ignored('restart');
    busy = true;
    try {
      await restartServer();
    } catch {
      fail('restart');
    } finally {
      busy = false;
    }
  }

  return { begin, login, logout, restart, checkSession };
}

module.exports = { createGate };
