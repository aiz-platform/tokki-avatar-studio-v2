//! What a motion draws round the figure (효과: a gust, dust at the feet, confetti, fire, steam). pipeline/motion_effects.py says what one may be.
//! The one place their rules are: worked out once (`puts`) and written two ways, as shapes for the app and as SVG text for the
//! studio's page (`Effects`, engine/ffi/page), which tools/pose_rig_lab/build.py builds into it.
use super::flat::Leaf;
use super::rig::*;
use super::svg::*;
use super::flattened;
use serde::Deserialize;
use std::collections::HashMap;
use std::f64::consts::{PI, TAU};
use std::fmt::Write;
use std::sync::Arc;

/// Frames all of a motion's effects take to come at its start and to go at its end.
const EFFECT_IN: f64 = 5.0;
const EFFECT_OUT: f64 = 8.0;
const LINE_POINTS: usize = 28;
/// (a bit in front of the figure falls beside its head)
const BESIDE: P = [46.0, 154.0];
/// More than a motion may have (motion_effects.MOST, SHAPES, BITS): a broken file asks for no endless drawing.
const MOST: usize = 64;
const MOST_BITS: usize = 200;
const MOST_STREAM: f64 = 4000.0;

#[derive(Deserialize)]
pub(super) struct EffectJson { name: String, kind: String, #[serde(default)] layer: String, #[serde(default)] on: String, #[serde(default)] pivot: P, shapes: Vec<ShapeJson>, #[serde(default)] tracks: HashMap<String, Keys>, #[serde(default)] scatter: Option<Scatter>, #[serde(default)] stream: Option<Stream>, #[serde(default)] bend: Option<Bend> }
#[derive(Deserialize)]
struct ShapeJson { d: String, color: String, #[serde(default)] width: f64 }
/// Many small bits, each its own way worked out from these.
#[derive(Deserialize)]
struct Scatter { count: usize, x: f64, y: f64, left: f64, right: f64, top: f64, bottom: f64, start: f64, over: f64, gone: f64, rise: f64, fall: f64, drift: f64, flutter: f64, spin: f64, small: f64, large: f64, front: f64 }

/// Bits that keep coming out of a place, each its own way since it came out.
#[derive(Deserialize)]
struct Stream { x: f64, y: f64, width: f64, dir: f64, spread: f64, fast: f64, pull: f64, drag: f64, rate: f64, puffs: f64, life: f64, born: f64, grown: f64, wobble: f64, aim: f64, start: f64, stop: f64 }
/// A drawing alive: waves run from its pivot out along `dir`, its tips each reaching at their own time.
#[derive(Deserialize)]
struct Bend { dir: f64, sway: f64, length: f64, speed: f64, lick: f64 }

/// A path as it is told, and (a line's) its points along it with the length so far, a run each, and its whole length.
struct Drawn { told: ShapeJson, path: Path, line: Option<Line>, /** its points 4 px apart at most: a drawing's that bends */ close: Vec<Vec<P>> }
type Line = (Vec<Vec<(P, f64)>>, f64);
enum Kind { Draw { pivot: P, /** as TRACKS */ tracks: [Option<Keys>; 9], bend: Option<Bend> }, Scatter(Scatter), Stream(Stream) }
pub struct Effect { name: String, shapes: Vec<Drawn>, front: bool, on: Option<usize>, kind: Kind }
const TRACKS: [(&str, f64); 9] = [("x", 0.0), ("y", 0.0), ("rotate", 0.0), ("scale", 1.0), ("show", 1.0), ("from", 0.0), ("to", 1.0), ("scaleX", 1.0), ("scaleY", 1.0)];
const SCALE_X: usize = 7;

/// A drawing put down at a frame: the effect's shapes, their outlines as told or (`lines`, one each) as they are now.
struct Put { bit: Option<usize>, front: bool, a: f64, to: P, turn: f64, size: P, /** its width and height told apart */ apart: bool, from: P, lines: Vec<Outlined> }
enum Outlined { Told, Now(D), Unseen }

struct Bit { x: f64, y: f64, turn: f64, size: f64, flat: f64, a: f64, front: bool }

/// A path as points along it.
fn along(d: &[Seg]) -> Line {
    let (mut runs, mut start, mut len): (Vec<Vec<(P, f64)>>, P, f64) = (vec![], [0.0; 2], 0.0);
    for s in d {
        if let Seg::M(p) = s { start = *p; runs.push(vec![(*p, len)]); continue }
        let Some(run) = runs.last_mut() else { continue };
        let a = run[run.len() - 1].0;
        let mut to = |p: P| { len += hyp(run[run.len() - 1].0, p); run.push((p, len)) };
        // (times i, then over 12, as the page: its thousandths fall alike)
        let mix = |a: P, b: P, i: f64| [a[0] + (b[0] - a[0]) * i / 12.0, a[1] + (b[1] - a[1]) * i / 12.0];
        let steps = |to: &mut dyn FnMut(P), at: &dyn Fn(f64) -> P| (1..=12).for_each(|i| to(at(i as f64)));
        match *s {
            Seg::L(p) => to(p),
            Seg::Z => to(start),
            Seg::Q(b, c) => steps(&mut to, &|t| mix(mix(a, b, t), mix(b, c, t), t)),
            Seg::C(b, c, e) => steps(&mut to, &|t| { let q = mix(b, c, t); mix(mix(mix(a, b, t), q, t), mix(q, mix(c, e, t), t), t) }),
            Seg::M(_) => {}
        }
    }
    (runs, len)
}

/// The share a..b of a line
fn part((runs, len): &Line, a: f64, b: f64) -> D {
    let (from, to, mut out) = (a * len, b * len, vec![]);
    for run in runs {
        let (lo, hi) = (from.max(run[0].1), to.min(run[run.len() - 1].1));
        if run.len() < 2 || hi - lo < 0.01 { continue }
        let mut i = 0;
        for k in 0..LINE_POINTS {
            let s = lo + (hi - lo) * k as f64 / (LINE_POINTS - 1) as f64;
            while i + 2 < run.len() && run[i + 1].1 < s { i += 1 }
            let ((p, at), (q, next)) = (run[i], run[i + 1]);
            let l = if next == at { 1.0 } else { next - at };
            let p = mix(p, q, ((s - at) / l).clamp(0.0, 1.0));
            out.push(if k == 0 { Seg::M(p) } else { Seg::L(p) });
        }
    }
    Arc::new(out)
}

/// The same chances for a scatter each time it is drawn (32-bit sums).
struct Chances(u32);
impl Chances {
    fn of(name: &str) -> Chances { Chances(name.encode_utf16().fold(2166136261, |h: u32, c| (h ^ u32::from(c)).wrapping_mul(16777619))) }
    fn next(&mut self) -> f64 {
        self.0 = self.0.wrapping_add(0x6D2B_79F5);
        let a = self.0;
        let mut t = (a ^ (a >> 15)).wrapping_mul(1 | a);
        t = t.wrapping_add((t ^ (t >> 7)).wrapping_mul(61 | t)) ^ t;
        f64::from(t ^ (t >> 14)) / 4294967296.0
    }
    fn between(&mut self, a: f64, b: f64) -> f64 { a + (b - a) * self.next() }
    /// each its own place in 0..1, spread evenly
    fn places(&mut self, n: usize) -> Vec<f64> {
        let mut v: Vec<f64> = (0..n).map(|i| (i as f64 + self.next()) / n as f64).collect();
        for i in (1..n).rev() { let j = (self.next() * (i + 1) as f64) as usize; v.swap(i, j) }
        v
    }
}

/// A scatter's bits at a frame, each its own place in the area (spread evenly), start, fall and sway.
fn bits(name: &str, s: &Scatter, f: f64) -> Vec<Bit> {
    let (n, mut r) = (s.count, Chances::of(name));
    let (xs, ys) = (r.places(n), r.places(n));
    (0..n).map(|i| {
        let t = f - (s.start + s.over * i as f64 / n as f64);
        let fall = s.fall * r.between(0.7, 1.3);
        let drift = s.drift * r.between(0.8, 1.2);
        let ph = r.between(0.0, 6.283);
        let beat = r.between(18.0, 32.0);
        let rise = s.rise * r.between(0.8, 1.2);
        let spin = s.spin * r.between(0.3, 1.0) * if r.next() < 0.5 { -1.0 } else { 1.0 };
        let tilt = if s.spin != 0.0 { r.between(0.0, 360.0) } else { 0.0 };
        let size = r.between(s.small, s.large);
        let front = r.next() < s.front;
        let on = t.max(0.0);
        let mut tx = s.left + (s.right - s.left) * xs[i];
        if front && s.spin != 0.0 && tx > BESIDE[0] && tx < BESIDE[1] {
            tx = if tx < 100.0 { s.left + (BESIDE[0] - s.left) * (tx - BESIDE[0]) / (100.0 - BESIDE[0]) } else { BESIDE[1] + (s.right - BESIDE[1]) * (tx - 100.0) / (BESIDE[1] - 100.0) };
        }
        let ty = s.top + (s.bottom - s.top) * ys[i];
        let bursts = rise > 2.0;
        let u = if bursts { 1.0 - (-3.5 * on / rise).exp() } else { 1.0 };
        let late = if bursts { (on - rise * 0.5).max(0.0) } else { on };
        let down = if bursts { late * late / (late + 8.0) } else { late };
        Bit { x: (if bursts { s.x + (tx - s.x) * u } else { tx }) + drift * down + s.flutter * (on / 12.0).min(1.0) * (ph + on * 6.283 / beat).sin(),
              y: (if bursts { s.y + (ty - s.y) * u } else { s.top }) + fall * down,
              turn: tilt + spin * on, size, flat: if s.spin != 0.0 { 0.35 + 0.65 * (ph + on * 5.0 / beat).cos().abs() } else { 1.0 },
              a: if t < 0.0 { 0.0 } else { (t / 2.0).min(1.0) * ((s.gone - (i % 6) as f64 - f) / EFFECT_OUT).clamp(0.0, 1.0) }, front }
    }).collect()
}

/// A line's points 4 px apart at most, a run each, to be bent.
fn close((runs, _): &Line) -> Vec<Vec<P>> {
    runs.iter().map(|run| {
        let mut out = vec![run[0].0];
        for w in run.windows(2) {
            let ((a, was), (b, len)) = (w[0], w[1]);
            let n = ((len - was) / 4.0).ceil().max(1.0);
            out.extend((1..=n as usize).map(|k| [a[0] + (b[0] - a[0]) * k as f64 / n, a[1] + (b[1] - a[1]) * k as f64 / n]));
        }
        out
    }).collect()
}

/// Every shape of a drawing alive at a frame: waves from the pivot out along `dir`, more the further out.
fn bent(shapes: &[Drawn], b: &Bend, [px, py]: P, f: f64) -> Vec<Outlined> {
    let (a, t) = (b.dir * PI / 180.0, f / 30.0);
    let u = [a.sin(), -a.cos()];
    let out = |[x, y]: P| (x - px) * u[0] + (y - py) * u[1];
    let far = shapes.iter().flat_map(|s| s.close.iter().flatten()).map(|p| out(*p)).fold(1.0, f64::max);
    let bend = |p: &P| {
        let ([x, y], d) = (*p, out(*p));
        if d <= 0.0 { return *p }
        let r = d / far;
        let at = TAU * ((y - py) * u[0] - (x - px) * u[1]) / (b.length * 0.8);
        let side = b.sway * r * (TAU * (d / b.length - b.speed * t)).sin();
        let more = d * b.lick * r * (0.32 * (at + TAU * b.speed * t * 1.1).sin() + 0.2 * (at * 2.3 - TAU * b.speed * t * 1.7 + 2.0).sin());
        [x + u[0] * more - u[1] * side, y + u[1] * more + u[0] * side]
    };
    shapes.iter().map(|s| Outlined::Now(Arc::new(s.close.iter().flat_map(|run| {
        let end = (s.told.width == 0.0).then_some(Seg::Z);
        run.iter().map(bend).enumerate().map(|(i, p)| if i == 0 { Seg::M(p) } else { Seg::L(p) }).chain(end)
    }).collect()))).collect()
}

/// A stream's bits seen at a frame: the number, place, turn and size of each.
fn stream(name: &str, s: &Stream, f: f64) -> Vec<(usize, P, f64, f64)> {
    let z = name.chars().fold(7u32, |a, c| (a * 31 + c as u32) % 997) as f64;
    let rnd = |n: f64| { let x = (n * 127.1 + 311.7).sin() * 43758.5453; x - x.floor() };
    let (d, keep, mut out) = (s.dir * PI / 180.0, 1.0 - s.drag, vec![]);
    for i in 0..((s.stop - s.start) / 30.0 * s.rate).floor() as usize + 1 {
        let n = i as f64;
        let mut at = (n + rnd(z + n) * 0.8) / s.rate;
        if s.puffs > 0.0 { let q = at * s.puffs; at = (q.floor() + (q % 1.0) * 0.3) / s.puffs }
        let (age, life) = (f - s.start - at * 30.0, (s.life * (0.8 + 0.4 * rnd(z + n * 3.3))).max(4.0));
        if age < 0.0 || age >= life { continue }
        let (u, way, fast) = (age / life, (s.dir + s.spread * (2.0 * rnd(z + n * 5.1) - 1.0)) * PI / 180.0, s.fast * (0.8 + 0.4 * rnd(z + n * 7.7)));
        let (vx, vy) = (way.sin() * fast, -way.cos() * fast);
        let gone = if keep < 1.0 { (1.0 - keep.powf(age)) / (1.0 - keep) } else { age };
        let (mouth, wob) = ((rnd(z + n * 9.2) - 0.5) * s.width, s.wobble * (age * 0.22 + n * 2.0).sin() * u);
        let size = (s.born + (s.grown - s.born) * u) * (0.8 + 0.4 * rnd(z + n * 2.2)) * (age / 3.0 + 0.2).min(1.0) * ((1.0 - u) * 5.0).min(1.0);
        if size < 0.02 { continue }
        let turn = if s.aim != 0.0 { (vx * keep.powf(age)).atan2(-(vy * keep.powf(age) + s.pull * age)) * 180.0 / PI } else { 0.0 };
        out.push((i, [s.x + mouth * d.cos() + vx * gone + wob * way.cos(), s.y + mouth * d.sin() + vy * gone + s.pull * age * age / 2.0 + wob * way.sin()], turn, size));
    }
    out
}

fn turned(deg: f64) -> M { let (s, c) = (deg % 360.0 * TAU / 360.0).sin_cos(); [c, s, -s, c, 0.0, 0.0] }

impl Effect {
    pub(super) fn all(told: Vec<EffectJson>) -> Option<Vec<Effect>> {
        let count: usize = told.iter().filter_map(|e| e.scatter.as_ref()).map(|s| s.count.min(MOST_BITS + 1)).sum();
        if told.len() > MOST || count > MOST_BITS { return None }
        told.into_iter().map(Effect::of).collect()
    }
    fn of(e: EffectJson) -> Option<Effect> {
        let odd = |v: f64| !(v.abs() < 1e5);
        if e.shapes.is_empty() || e.shapes.len() > MOST || e.shapes.iter().any(|s| odd(s.width)) || e.pivot.into_iter().any(odd) { return None }
        let on = match &*e.on { "head" => Some(HEAD), "body" => Some(TORSO), "stage" | "" => None, _ => return None };
        let kind = match (&*e.kind, e.scatter, e.stream) {
            ("scatter", Some(s), _) => {
                if [s.x, s.y, s.left, s.right, s.top, s.bottom, s.start, s.over, s.gone, s.rise, s.fall, s.drift, s.flutter, s.spin, s.small, s.large, s.front].into_iter().any(odd) { return None }
                Kind::Scatter(s)
            }
            ("stream", _, Some(s)) => {
                if [s.x, s.y, s.width, s.dir, s.spread, s.fast, s.pull, s.drag, s.rate, s.puffs, s.life, s.born, s.grown, s.wobble, s.start, s.stop].into_iter().any(odd)
                    || s.rate <= 0.0 || (s.stop - s.start) / 30.0 * s.rate > MOST_STREAM { return None }
                Kind::Stream(s)
            }
            ("draw", ..) => {
                if e.tracks.iter().any(|(ch, k)| !TRACKS.iter().any(|t| t.0 == ch) || !keyed(k)) { return None }
                if e.bend.as_ref().is_some_and(|b| [b.dir, b.sway, b.length, b.speed, b.lick].into_iter().any(odd) || b.length <= 0.0) { return None }
                let mut tracks = e.tracks;
                Kind::Draw { pivot: e.pivot, tracks: TRACKS.map(|t| tracks.remove(t.0)), bend: e.bend }
            }
            _ => return None,
        };
        let bends = matches!(kind, Kind::Draw { bend: Some(_), .. });
        let shapes = e.shapes.into_iter().map(|told| {
            let (d, color) = (shared(&told.d).ok()?, Some(Arc::from(&*told.color)));
            let line = told.width > 0.0;
            let paint = if line { Paint { fill: Some("none".into()), stroke: color, width: Some(told.width), ..Paint::default() } } else { Paint { fill: color, ..Paint::default() } };
            Some(Drawn { line: line.then(|| along(&d)), close: if bends { close(&along(&d)) } else { vec![] }, path: Path::new(d, paint), told })
        }).collect::<Option<_>>()?;
        Some(Effect { name: e.name, shapes, front: e.layer == "front", on, kind })
    }

    /// The bone it goes with, if any does.
    pub fn on(&self) -> Option<usize> { self.on }
    /// (motion_effects.ahead, page.html aheadFx: such a motion stays in the studio)
    fn ahead(&self) -> bool {
        match &self.kind { Kind::Draw { tracks, bend, .. } => bend.is_some() || tracks[SCALE_X..].iter().any(Option::is_some), Kind::Stream(_) => true, Kind::Scatter(_) => false }
    }

    /// Its drawings at a frame, back to front. `all`: how much of every effect shows.
    fn puts(&self, f: f64, all: f64) -> Vec<Put> {
        match &self.kind {
            Kind::Scatter(s) => bits(&self.name, s, f).into_iter().enumerate().map(|(i, b)| Put { bit: Some(i), front: b.front, a: b.a * all, to: [b.x, b.y], turn: b.turn, size: [b.size, b.size * b.flat], apart: true, from: [0.0; 2], lines: vec![] }).collect(),
            Kind::Stream(s) => stream(&self.name, s, f).into_iter().map(|(i, to, turn, k)| Put { bit: Some(i), front: self.front, a: all, to, turn, size: [k, k], apart: false, from: [0.0; 2], lines: vec![] }).collect(),
            Kind::Draw { pivot, tracks, bend } => {
                let [x, y, turn, scale, show, from, to, wide, high]: [f64; 9] = std::array::from_fn(|i| tracks[i].as_ref().map_or(TRACKS[i].1, |k| curve(k, f)));
                let (a, b) = (from.clamp(0.0, 1.0), to.clamp(0.0, 1.0));
                let lines = match bend {
                    Some(bend) if tracks[5].is_none() && tracks[6].is_none() => bent(&self.shapes, bend, *pivot, f),
                    _ if a > 0.0 || b < 1.0 => self.shapes.iter().map(|p| match p.line.as_ref().map(|l| part(l, a, b)) { None => Outlined::Told, Some(d) if d.is_empty() => Outlined::Unseen, Some(d) => Outlined::Now(d) }).collect(),
                    _ => vec![],
                };
                vec![Put { bit: None, front: self.front, a: show.clamp(0.0, 1.0) * all, to: [pivot[0] + x, pivot[1] + y], turn, size: [(scale * wide).max(0.001), (scale * high).max(0.001)],
                           apart: tracks[SCALE_X..].iter().any(Option::is_some), from: *pivot, lines }]
            }
        }
    }

    /// It at a frame: behind the figure and in front of it.
    fn at(&self, f: f64, all: f64, put: &dyn Fn(usize) -> M) -> [Nodes; 2] {
        let mut out: [Nodes; 2] = Default::default();
        for p in self.puts(f, all) {
            let m = mul(&mul(&tr(p.to[0], p.to[1]), &turned(p.turn)), &mul(&[p.size[0], 0.0, 0.0, p.size[1], 0.0, 0.0], &tr(-p.from[0], -p.from[1])));
            let kids = self.shapes.iter().enumerate().filter_map(|(i, s)| match p.lines.get(i) { None | Some(Outlined::Told) => Some(s.path.clone()), Some(Outlined::Now(d)) => Some(Path { d: d.clone(), ..s.path.clone() }), Some(Outlined::Unseen) => None }).map(Node::Path).collect();
            out[usize::from(p.front)].push(group(Group { m: self.on.map_or(m, |b| mul(&put(b), &m)), opacity: p.a, kids, ..Group::default() }));
        }
        out
    }

    /// It as SVG text, on one layer.
    fn text(&self, f: f64, all: f64, front: bool) -> String {
        let (mut out, ahead) = (String::new(), if self.ahead() { " data-ahead=\"\"" } else { "" });
        for p in self.puts(f, all).into_iter().filter(|p| p.front == front) {
            let mut kids = String::new();
            for (i, s) in self.shapes.iter().enumerate() {
                let paint = if s.told.width > 0.0 { format!("fill=\"none\" stroke=\"{}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"", s.told.color, s.told.width) } else { format!("fill=\"{}\"", s.told.color) };
                let d = match p.lines.get(i) { None | Some(Outlined::Told) => s.told.d.clone(), Some(Outlined::Now(d)) => written(d), Some(Outlined::Unseen) => continue };
                let _ = write!(kids, "<path d=\"{d}\" {paint}/>");
            }
            if kids.is_empty() { continue }
            let bit = p.bit.map_or(String::new(), |i| format!("-{i}"));
            let size = if p.apart { format!("{} {}", f3(p.size[0]), f3(p.size[1])) } else { f3(p.size[0]) };
            let back = if p.bit.is_none() { format!(" translate({} {})", f3(-p.from[0]), f3(-p.from[1])) } else { String::new() };
            let _ = write!(out, "<g data-v2=\"effect-{}{bit}\"{ahead} opacity=\"{}\" transform=\"translate({} {}) rotate({}) scale({size}){back}\">{kids}</g>", self.name, f3(p.a), f3(p.to[0]), f3(p.to[1]), f3(p.turn));
        }
        out
    }
}

/// page.html f3: a number to a thousandth, as JavaScript writes it (halves away from zero where toFixed has them so)
fn f3(v: f64) -> String {
    let x = v * 1000.0;
    let r = (x + 0.5).floor();
    let n = if ((x - r).abs() - 0.5).abs() >= 1e-6 { r / 1000.0 }
        else if (v * 16.0).fract() == 0.0 { ((v.abs() * 1000.0 + 0.5).floor() / 1000.0).copysign(v) }  // (a half that a double holds)
        else { format!("{v:.3}").parse().unwrap_or(v) };
    if n == 0.0 { "0".into() } else { n.to_string() }
}
fn written(d: &[Seg]) -> String {
    d.iter().fold(String::new(), |mut s, q| {
        let _ = match q { Seg::M(p) => write!(s, "M{} {}", f3(p[0]), f3(p[1])), Seg::L(p) => write!(s, "L{} {}", f3(p[0]), f3(p[1])), Seg::Z => write!(s, "Z"), _ => Ok(()) };
        s
    })
}

/// A motion's effects for the studio's page.
pub struct Effects(Vec<Effect>);
impl Effects {
    pub fn from_json(json: &str) -> Option<Effects> { Effect::all(serde_json::from_str(json).ok()?).map(Effects) }
    /// Those of one layer at frame `f` of `n` as SVG. `head`, `body`: the matrix(..) of each bone from where it rests.
    pub fn svg(&self, f: f64, n: f64, front: bool, head: &str, body: &str) -> String {
        let all = shown(f, n);
        self.0.iter().map(|e| match (e.text(f, all, front), e.on) {
            (s, Some(b)) if !s.is_empty() => format!("<g transform=\"{}\">{s}</g>", if b == HEAD { head } else { body }),
            (s, _) => s,
        }).collect()
    }
}
fn shown(f: f64, frames: f64) -> f64 { (f / EFFECT_IN).min((frames - f) / EFFECT_OUT).clamp(0.0, 1.0) }

/// All of a motion's effects at a frame, as shapes: behind the figure, and in front of it. `put`: from where a bone rests
/// to where it is.
pub fn shapes(list: &[Effect], f: f64, frames: f64, put: &dyn Fn(usize) -> M) -> [Vec<Leaf>; 2] {
    let all = shown(f, frames);
    let mut out: [Vec<Leaf>; 2] = Default::default();
    if all <= 0.0 { return out }
    for e in list { for (to, nodes) in out.iter_mut().zip(e.at(f, all, put)) { to.extend(flattened(&nodes)) } }
    out
}

#[cfg(test)]
mod test {
    use super::*;

    /// (what the page is given)
    #[test]
    fn the_text_is_the_pages() {
        for (v, t) in [(0.0625, "0.063"), (-0.0625, "-0.063"), (1.0005, "1"), (-0.0001, "0"), (12.0, "12"), (2.34567, "2.346")] { assert_eq!(f3(v), t, "{v}") }
        let told = r##"[{"name":"line","kind":"draw","layer":"front","on":"head","shapes":[{"d":"M0 0L30 0","color":"#4488CC","width":3},{"d":"M0 0Q5 5 9 0Z","color":"#FFFFFF","width":0}],"pivot":[10,20],"tracks":{"to":[[0,0.5],[60,0.5]],"scaleY":[[0,2],[60,2]]}}]"##;
        let fx = Effects::from_json(told).unwrap();
        assert_eq!(fx.svg(30.0, 60.0, false, "H", "B"), "");
        let got = fx.svg(30.0, 60.0, true, "H", "B");
        assert!(got.starts_with(r##"<g transform="H"><g data-v2="effect-line" data-ahead="" opacity="1" transform="translate(10 20) rotate(0) scale(1 2) translate(-10 -20)"><path d="M0 0L0.556 0L"##), "{got}");
        assert!(got.ends_with(r##"L15 0" fill="none" stroke="#4488CC" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><path d="M0 0Q5 5 9 0Z" fill="#FFFFFF"/></g></g>"##), "{got}");
    }
}
