// An outfit of an item Lottie release (item_lottie.py) as one Lottie, for one player in place of one a file: a reference
// to port to Swift or Kotlin. docs/item-lottie-merge.md.

// worn: {slot: item}, e.g. {top: "top001", bottom: "bottom001", socks: "socks001"} (no shoes: left out; no socks either: bare feet) -> the parts to load, from the back
function pick(release, motion, worn) {
  const find = (slot, item) => release.items.find((i) => i.slot === slot && i.item === item);
  const key = (slot) => worn[slot] && `${slot}/${worn[slot]}`;
  const outfit = key("bottom") || key("setup") || key("spitem"), shoes = key("shoes") || "none";
  const hat = worn.headwear && find("headwear", worn.headwear), covers = hat?.covers || [];
  const on = Object.entries(worn).filter(([, item]) => item);
  if (worn.bottom && !worn.shoes && !worn.socks) on.push(["socks", "none"]);  // bare feet
  if (worn.head !== "sample" && find("head", "marks")) on.push(["head", "marks"]);  // the motion's own marks, on any head but the sample
  return on.flatMap(([slot, item]) => {
    const kinds = find(slot, item)?.motions[motion];
    if (!kinds) throw new Error(`릴리즈에 없습니다: ${slot}/${item} (${motion})`);
    const partner = slot === "bottom" ? key("top") : outfit;
    const kind = kinds.find((k) => (!k.with || k.with.includes(partner)) && (!k.shoes || k.shoes.includes(shoes))
      && (k.alone === undefined || k.alone === (shoes === "none"))
      && (!k.covered || (k.covered.length === covers.length && k.covered.every((c) => covers.includes(c)))));
    if (!kind) throw new Error(`함께 입을 모양이 없습니다: ${slot}/${item} (${motion}, ${partner}, ${shoes})`);
    return kind.parts;
  }).sort((a, b) => a.band - b.band);
}

// A copy: the file's own data stays as it was, for the next outfit.
function dyed(layer, colour) {
  const rgb = [1, 3, 5].map((i) => parseInt(colour.slice(i, i + 2), 16) / 255);
  return JSON.parse(JSON.stringify(layer), (_, v) => (v?.ty === "fl" ? { ...v, c: { a: 0, k: [...rgb, 1] } } : v));
}

// files: {a part's "file": its Lottie, parsed} -> {parts, lottie}
function merge(release, motion, worn, files) {
  const parts = pick(release, motion, worn);
  const sock = worn.socks && release.items.find((i) => i.slot === "socks" && i.item === worn.socks).colour;
  const own = parts.find((p) => p.loop);
  if (own) throw new Error(`혼자 반복하는 아이템이라 하나로 합칠 수 없습니다. 파일마다 따로 재생하세요: ${own.file}`);
  const layers = [...parts].reverse().flatMap((p) => {  // (a Lottie's first layer is its front one)
    if (!files[p.file]) throw new Error(`파일을 읽지 않았습니다: ${p.file}`);
    return files[p.file].layers.map((layer) => (p.foot && sock ? dyed(layer, sock) : layer));
  }).map((layer, i) => ({ ...layer, ind: i + 1 }));
  const op = release.motions.find((m) => m.name === motion).frames;
  return { parts, lottie: { v: "5.7.0", fr: release.fps, ip: 0, op, w: release.width, h: release.height, nm: motion, ddd: 0, assets: [], layers } };
}

if (typeof module !== "undefined") module.exports = { pick, merge };
