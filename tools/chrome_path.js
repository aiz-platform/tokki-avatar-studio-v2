// How the tests and the checks start Chrome: puppeteer.launch(require('<this>')). One of its own (./run.sh puts it in tools/chrome), not the Mac's
// Google Chrome: one of those left running with no window kept the Mac's own from opening, macOS took it for the app already open.
// Drawn on the GPU, as the Mac's own draws: on the CPU (this one's default) edges move less, and a blink counted as a jump (pipeline/checks.py).
module.exports = {
  executablePath: require('path').join(__dirname, 'chrome', 'current', 'chrome-headless-shell'),
  headless: 'shell', args: ['--enable-gpu', '--use-angle=metal'],
};
