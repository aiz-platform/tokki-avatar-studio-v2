'use strict';
// Loaded into every page of the window, with the sandbox and context isolation on. It gives the buttons of the local pages
// (pages/stopped.html: 「다시 시작」, pages/login.html: 「구글로 로그인」); the studio's pages, from http, get
// 「로그아웃」 alone, and only in a run that asked for the sign-in (main.js's additionalArguments).
// (The shell checks which page a message comes from: see main.js.)
const { contextBridge, ipcRenderer } = require('electron');

if (location.protocol === 'file:') {
  contextBridge.exposeInMainWorld('avatarShell', {
    restart: () => ipcRenderer.send('shell:restart'),
    login: () => ipcRenderer.send('shell:login'),
  });
} else if (process.argv.includes('--avatar-login')) {
  contextBridge.exposeInMainWorld('avatarShell', { logout: () => ipcRenderer.send('shell:logout') });
}
