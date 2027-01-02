// 말로 만들기 (헤어) in the studio's page (tests/test_words_make.py): a hair asked for by words with a reference picture, its three
// versions drawn, one of them changed by words, looked at in another colour, in another motion and under a hat, its SVGs in one file.
// node viewer_words_make.js <studio url> <picture> [folder for screenshots]
const path = require("path");
const R = path.resolve(__dirname, "..");
const puppeteer = require(path.join(R, "tools", "node_modules", "puppeteer-core"));
const [url, picture, shots] = process.argv.slice(2);
const T = 300000;
(async () => {
  const b = await puppeteer.launch(require(path.join(R, "tools", "chrome_path")));
  const g = await b.newPage(), errors = [];
  g.on("pageerror", (e) => errors.push(e.message));
  await g.setViewport({ width: 1400, height: 1500 });
  const shot = async (n) => { if (shots) await g.screenshot({ path: path.join(shots, `${n}.png`) }); };
  const ready = async (f) => {
    await new Promise((r) => setTimeout(r, 400));
    await f.waitForFunction(() => document.querySelector("#pairSays")?.textContent === "" && document.querySelector("#pair1").innerHTML.length > 500, { timeout: 90000 });
    await new Promise((r) => setTimeout(r, 400));
  };
  const frame = async () => { const f = await (await g.$("#draft-frame")).contentFrame(); await f.waitForSelector("#pair1", { timeout: 90000 }); await ready(f); return f; };
  const versions = () => g.$$eval("#hair-looks button", (x) => x.length);
  await g.goto(url);
  await g.waitForFunction(() => [...document.querySelectorAll("#tabs button")].some((b) => b.textContent === "헤어"), { timeout: 60000 });
  await g.evaluate(() => [...document.querySelectorAll("#tabs button")].find((b) => b.textContent === "헤어").click());
  const maker = () => [...document.querySelectorAll("#grid .cell")].find((c) => c.textContent.includes("말로 만들기"));
  await g.waitForFunction(maker, { timeout: 30000 });
  await g.evaluate(`(${maker})().click()`);
  await g.waitForFunction(() => !document.getElementById("btn-hair-go").disabled, { timeout: 20000 });
  await g.type("#hair-name", "새 파마");
  await g.type("#hair-request", "뽀글뽀글 아줌마 파마. 앞머리에 분홍 헤어롤 하나");
  await (await g.$("#hair-file")).uploadFile(picture);
  await g.waitForSelector("#hair-refs img");
  await shot("1");
  await g.click("#btn-hair-go");
  await g.waitForFunction(() => document.querySelectorAll("#hair-looks button").length === 3 || /않|없/.test(document.getElementById("hair-status").textContent), { timeout: T });
  if (await versions() !== 3) throw new Error(await g.$eval("#hair-status", (x) => x.textContent));
  let f = await frame();
  const first = { title: await g.$eval("#draft-title", (x) => x.textContent), asked: await g.$eval("#draft-said b", (x) => x.textContent), refs: await g.$$eval("#hair-refs img", (x) => x.length) };
  await shot("2");
  await g.evaluate(() => document.querySelectorAll("#hair-looks button")[1].click());
  await g.waitForFunction(() => document.querySelectorAll("#hair-looks button")[1].getAttribute("aria-pressed") === "true");
  await g.type("#hair-request", "헤어롤을 조금 더 크게 하고, 왼쪽 귀 위를 더 풍성하게");
  await g.click("#btn-hair-go");
  await g.waitForFunction(() => document.querySelectorAll("#hair-looks button").length === 4, { timeout: T });
  await g.waitForFunction(() => !document.getElementById("draft-effect").hidden, { timeout: T });
  f = await frame();
  const second = { v: await g.$eval("#hair-looks [aria-pressed=true]", (x) => x.textContent), asked: await g.$eval("#draft-said b", (x) => x.textContent) };
  await shot("3");
  await g.evaluate(() => [...document.querySelectorAll("#draft-colors button")][6].click());
  await ready(f);
  await f.select("#pairMore", "auto_shy");
  await ready(f);
  const beside = await f.$$eval(".pair figcaption", (x) => x.map((c) => c.textContent));
  const colored = await f.$eval("#pair1", (x) => x.innerHTML.toLowerCase().includes("#2dba47"));
  await shot("4");
  const zip = await g.evaluate(async () => { const a = [...document.querySelectorAll("#draft-layers a")].at(-1), r = await fetch(a.href); return [a.textContent, r.status, (await r.arrayBuffer()).byteLength]; });
  // a hat the same way, over a long hair too
  await g.click("#btn-draft-back");
  const tab = (row, text) => g.evaluate((row, text) => [...document.querySelectorAll(`#${row} button`)].find((x) => x.textContent === text)?.click(), row, text);
  await tab("tabs", "악세사리"); await tab("subtabs", "헤드웨어");
  await g.waitForFunction(maker, { timeout: 30000 });
  await g.evaluate(`(${maker})().click()`);
  const whole = await g.$eval("#hair-whole", (x) => x.textContent);
  await g.type("#hair-request", "마법사 모자");
  await g.click("#btn-hair-go");
  await g.waitForFunction(() => document.querySelectorAll("#hair-looks button").length === 3 && /헤드웨어/.test(document.getElementById("draft-about").textContent), { timeout: T });
  await g.waitForFunction(() => !document.getElementById("draft-effect").hidden, { timeout: T });
  f = await frame();
  const before = await f.$eval("#pair1", (x) => x.innerHTML.includes("back_hair"));
  const hair = await g.$$eval("#draft-hat button", (x) => x.map((c) => c.textContent));
  await g.evaluate(() => document.querySelectorAll("#draft-hat button")[1].click());
  await ready(f);
  const hat = { versions: await versions(), whole, colors: await g.$eval("#draft-colors", (x) => x.checkVisibility()), drawn: await f.$eval("#pair1", (x) => /#d9a036/i.test(x.innerHTML)), hair,
                long: !before && await f.$eval("#pair1", (x) => x.innerHTML.includes("back_hair")) };
  await shot("5");
  // what is worn on the face: nothing more to choose
  await g.click("#btn-draft-back");
  await tab("subtabs", "페이스템");
  await g.waitForFunction(() => document.querySelector("#subtabs [aria-pressed=true], #subtabs [aria-selected=true]")?.textContent === "페이스템" || document.querySelector('#grid .cell[title^="faceitem"]'), { timeout: 30000 });
  await g.waitForFunction(maker, { timeout: 30000 });
  await g.evaluate(`(${maker})().click()`);
  const face = { asks: await g.$eval("#hair-request-label", (x) => x.textContent), whole: await g.$eval("#hair-long-row", (x) => x.checkVisibility()) };
  // a thing in the hand, and its card in the list
  await tab("tabs", "바디템"); await tab("subtabs", "아이템");
  await g.waitForFunction(() => document.querySelector('#grid .cell[title^="item0"]'), { timeout: 30000 });
  await g.evaluate(`(${maker})().click()`);
  await g.$eval("#hair-name", (x) => { x.value = "새 당근"; });
  await g.type("#hair-request", "당근");
  await g.click("#btn-hair-go");
  await g.waitForFunction(() => document.querySelectorAll("#hair-looks button").length === 3 && /새 당근/.test(document.getElementById("draft-title").textContent), { timeout: T });
  const held = { drawn: await g.$eval("#hair-looks img", (x) => x.complete ? x.naturalWidth > 0 : new Promise((r) => { x.onload = () => r(true); x.onerror = () => r(false); })) };
  await shot("6");
  await g.click("#btn-draft-back");
  held.listed = await g.waitForFunction(() => [...document.querySelectorAll("#grid .cell")].some((c) => c.textContent.includes("새 당근")), { timeout: 15000 }).then(() => true, () => false);
  // a whole outfit, by words alone: its top, bottom and shoes a drawing each
  await tab("tabs", "셋업");
  await g.waitForFunction(() => document.querySelector('#grid .cell[title^="setup"]'), { timeout: 30000 });
  const cells = await g.$$eval("#grid .cell.upload", (x) => x.map((c) => c.querySelector(".name").textContent));
  await g.evaluate(`(${maker})().click()`);
  await g.type("#hair-request", "빨간 트레이닝복");
  await g.click("#btn-hair-go");
  await g.waitForFunction(() => document.querySelectorAll("#hair-looks button").length === 3 && /셋업 시안/.test(document.getElementById("draft-about").textContent), { timeout: T });
  await g.waitForFunction(() => !document.getElementById("draft-frame").hidden, { timeout: T });
  const whole3 = { cells, layers: await g.$$eval("#draft-layers b", (x) => x.map((c) => c.textContent)), again: await g.$$eval("#draft-layers button", (x) => x.length),
                   pair: await g.$$eval("#draft-view button", (x) => x.map((c) => c.textContent)), hat: await g.$eval("#draft-hat", (x) => x.checkVisibility()) };
  await shot("7");
  await b.close();
  console.log(JSON.stringify({ whole3, first, second, beside, colored, zip, hat, face, held, errors }));
})().catch((e) => { console.error(e); process.exit(1); });
