//! What a motion draws round the figure (효과: a gust, dust at the feet, confetti, fire, steam). pipeline/motion_effects.py says what one may be.
//! The one place their rules are: worked out once (`puts`) and written two ways, as shapes for the app and as SVG text for the
//! studio's page (`Effects`, engine/ffi/page), which tools/pose_rig_lab/build.py builds into it. What a Lottie cannot hold (`ahead`) goes
//! to the app as pictures, an FX layer (`Effects::layers`, drawn by ../fx.rs).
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
/// Of an FX layer: its shapes, and those seen at once and the points of a shape; px a bent outline may be off, and between its points.
const FX_ALL: usize = 1024;
const FX_MOST: usize = 256;
const FX_FINE: f64 = 0.1;
const FX_FAR: f64 = 8.0;

#[derive(Deserialize)]
pub(super) struct EffectJson { name: String, kind: String, #[serde(default)] layer: String, #[serde(default)] on: String, #[serde(default)] pivot: P, shapes: Vec<ShapeJson>, #[serde(default)] tracks: HashMap<String, Keys>, #[serde(default)] scatter: Option<Scatter>, #[serde(default)] stream: Option<Stream>, #[serde(default)] bend: Option<Bend>,
    #[serde(default)] label: String, #[serde(default)] lit: bool, /** the page's: where on its stage it is drawn for the eye or the mouth it is put on */ #[serde(default)] spot: P }
#[derive(Deserialize)]
struct ShapeJson { d: String, color: String, #[serde(default)] width: f64, #[serde(default)] shade: Option<Shade> }
/// A gradient in the outline's own box: from its first stop to its last the way `dir` (0 up, 90 right), or out from the middle.
#[derive(Deserialize)]
struct Shade { kind: String, #[serde(default)] dir: f64, stops: Vec<(f64, String, f64)> }
/// Many small bits, each its own way worked out from these.
#[derive(Deserialize)]
struct Scatter { count: usize, x: f64, y: f64, left: f64, right: f64, top: f64, bottom: f64, start: f64, over: f64, gone: f64, rise: f64, fall: f64, drift: f64, flutter: f64, spin: f64, small: f64, large: f64, front: f64 }

/// Bits that keep coming out of a place, each its own way since it came out.
#[derive(Deserialize)]
struct Stream { x: f64, y: f64, width: f64, dir: f64, spread: f64, fast: f64, pull: f64, drag: f64, rate: f64, puffs: f64, life: f64, born: f64, grown: f64, wobble: f64, aim: f64, start: f64, stop: f64, /** what came out stays where it was */ #[serde(default)] stay: f64 }
/// A drawing alive: waves run from its pivot out along `dir`, its tips each reaching at their own time.
#[derive(Deserialize)]
struct Bend { dir: f64, sway: f64, length: f64, speed: f64, lick: f64 }

/// A path as it is told, and (a line's) its points along it with the length so far, a run each, and its whole length.
struct Drawn { told: ShapeJson, path: Path, line: Option<Line>, /** its points 4 px apart at most: a drawing's that bends */ close: Vec<Vec<P>> }
type Line = (Vec<Vec<(P, f64)>>, f64);
enum Kind { Draw { pivot: P, /** as TRACKS */ tracks: [Option<Keys>; 9], bend: Option<Bend> }, Scatter(Scatter), Stream(Stream) }
pub struct Effect { name: String, label: String, shapes: Vec<Drawn>, place: Place, on: Option<usize>, /** the same as it is told */ goes: String, lit: bool, spot: P, /** among some `ahead`: a line is cut at its own bends */ fine: bool, kind: Kind }
#[derive(Clone, Copy, PartialEq)]
enum Place { Back, Body, Face, Front }
const PLACES: [(&str, Place); 4] = [("back", Place::Back), ("body", Place::Body), ("face", Place::Face), ("front", Place::Front)];
const TRACKS: [(&str, f64); 9] = [("x", 0.0), ("y", 0.0), ("rotate", 0.0), ("scale", 1.0), ("show", 1.0), ("from", 0.0), ("to", 1.0), ("scaleX", 1.0), ("scaleY", 1.0)];
const SCALE_X: usize = 7;

/// A drawing put down at a frame: the effect's shapes, their outlines as told or (`lines`, one each) as they are now.
struct Put { bit: Option<usize>, /** the frame it came out at */ born: Option<f64>, place: Place, a: f64, to: P, turn: f64, size: P, /** its width and height told apart */ apart: bool, from: P, lines: Vec<Outlined> }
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

/// The share from..to (as lengths) of a run of a line: at the points `kept`, as many however much of it is drawn, else evenly.
fn part_of(run: &[(P, f64)], from: f64, to: f64, kept: Option<&[usize]>) -> Option<Vec<P>> {
    let (lo, hi) = (from.max(run[0].1), to.min(run[run.len() - 1].1));
    if run.len() < 2 || hi - lo < 0.01 { return None }
    let mut i = 0;
    Some((0..kept.map_or(LINE_POINTS, <[usize]>::len)).map(|k| {
        let s = kept.map_or_else(|| lo + (hi - lo) * k as f64 / (LINE_POINTS - 1) as f64, |kept| run[kept[k]].1.clamp(lo, hi));
        while i + 2 < run.len() && run[i + 1].1 < s { i += 1 }
        let ((p, at), (q, next)) = (run[i], run[i + 1]);
        let l = if next == at { 1.0 } else { next - at };
        mix(p, q, ((s - at) / l).clamp(0.0, 1.0))
    }).collect())
}
fn part((runs, len): &Line, a: f64, b: f64, fine: bool) -> D {
    Arc::new(runs.iter().filter_map(|run| part_of(run, a * len, b * len, line_points(run, fine).as_deref())).flat_map(|r| r.into_iter().enumerate().map(|(k, p)| if k == 0 { Seg::M(p) } else { Seg::L(p) })).collect())
}
fn line_points(run: &[(P, f64)], fine: bool) -> Option<Vec<usize>> {
    fine.then(|| enough(&run.iter().map(|p| p.0).collect::<Vec<_>>())).filter(|kept| kept.len() <= FX_MOST)
}
/// Which points of a run are enough to draw it by.
fn enough(run: &[P]) -> Vec<usize> {
    let (mut keep, mut todo) = (vec![0, run.len() - 1], vec![(0, run.len() - 1)]);
    while let Some((a, z)) = todo.pop() {
        let ([p, q], mut at, mut off) = ([run[a], run[z]], 0, FX_FINE);
        let l = hyp(p, q);
        for (i, r) in run.iter().enumerate().take(z).skip(a + 1) {
            let d = if l < 0.01 { hyp(p, *r) } else { ((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])).abs() / l };
            if d > off { (off, at) = (d, i) }
        }
        if at == 0 && l > FX_FAR && z - a > 1 { at = (a + z) / 2 }
        if at > 0 { keep.push(at); todo.extend([(a, at), (at, z)]) }
    }
    keep.sort_unstable();
    keep.dedup();
    keep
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

/// A stream's bits seen at a frame: the number, place, turn and size of each, and the frame it came out at.
fn stream(name: &str, s: &Stream, f: f64) -> Vec<(usize, P, f64, f64, f64)> {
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
        out.push((i, [s.x + mouth * d.cos() + vx * gone + wob * way.cos(), s.y + mouth * d.sin() + vy * gone + s.pull * age * age / 2.0 + wob * way.sin()], turn, size, round(f - age)));
    }
    out
}

fn turned(deg: f64) -> M { let (s, c) = (deg % 360.0 * TAU / 360.0).sin_cos(); [c, s, -s, c, 0.0, 0.0] }

impl Effect {
    pub(super) fn all(told: Vec<EffectJson>) -> Option<Vec<Effect>> {
        let count: usize = told.iter().filter_map(|e| e.scatter.as_ref()).map(|s| s.count.min(MOST_BITS + 1)).sum();
        if told.len() > MOST || count > MOST_BITS { return None }
        let mut all: Vec<Effect> = told.into_iter().map(Effect::of).collect::<Option<_>>()?;
        let fine = all.iter().any(Effect::ahead);
        all.iter_mut().for_each(|e| e.fine = fine);
        Some(all)
    }
    fn of(e: EffectJson) -> Option<Effect> {
        let odd = |v: f64| !(v.abs() < 1e5);
        if e.shapes.is_empty() || e.shapes.len() > MOST || e.shapes.iter().any(|s| odd(s.width)) || e.pivot.into_iter().chain(e.spot).any(odd) { return None }
        if e.shapes.iter().filter_map(|s| s.shade.as_ref()).any(|s| odd(s.dir) || s.stops.iter().any(|t| odd(t.0) || odd(t.2))) { return None }
        // (a scatter goes with nothing: its bits are all over the stage)
        let on = match &*e.on { _ if e.kind == "scatter" => None, "head" | "eyeL" | "eyeR" | "mouth" => Some(HEAD), "body" => Some(TORSO), "handL" => Some(fore(0)), "handR" => Some(fore(1)), "stage" | "" => None, _ => return None };
        let place = PLACES.iter().find(|p| p.0 == e.layer).map_or(Place::Back, |p| p.1);
        let kind = match (&*e.kind, e.scatter, e.stream) {
            ("scatter", Some(s), _) => {
                if [s.x, s.y, s.left, s.right, s.top, s.bottom, s.start, s.over, s.gone, s.rise, s.fall, s.drift, s.flutter, s.spin, s.small, s.large, s.front].into_iter().any(odd) { return None }
                Kind::Scatter(s)
            }
            ("stream", _, Some(s)) => {
                if [s.x, s.y, s.width, s.dir, s.spread, s.fast, s.pull, s.drag, s.rate, s.puffs, s.life, s.born, s.grown, s.wobble, s.start, s.stop, s.stay].into_iter().any(odd)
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
        Some(Effect { name: e.name, label: e.label, shapes, place, on, goes: if on.is_some() { e.on } else { String::new() }, lit: e.lit, spot: e.spot, fine: false, kind })
    }

    /// The bone it goes with, if any does.
    pub fn on(&self) -> Option<usize> { self.on }
    /// Whether no Lottie can hold it (motion_effects.ahead): the app gets the effects of such a motion as pictures.
    fn ahead(&self) -> bool {
        self.lit || matches!(self.place, Place::Body | Place::Face) || !matches!(&*self.goes, "" | "head" | "body") || self.shapes.iter().any(|s| s.told.shade.is_some())
            || match &self.kind { Kind::Draw { tracks, bend, .. } => bend.is_some() || tracks[SCALE_X..].iter().any(Option::is_some), Kind::Stream(_) => true, Kind::Scatter(_) => false }
    }
    /// A stream whose mouth alone goes with what it is on: what comes out falls down, however the hand is turned.
    fn upright(&self) -> Option<&Stream> {
        match &self.kind { Kind::Stream(s) if self.on.is_some() && (s.stay != 0.0 || !matches!(&*self.goes, "head" | "body")) => Some(s), _ => None }
    }
    fn bit_place(&self, front: bool) -> Place { if matches!(self.place, Place::Body | Place::Face) { self.place } else if front { Place::Front } else { Place::Back } }

    /// Its drawings at a frame, back to front. `all`: how much of every effect shows.
    fn puts(&self, f: f64, all: f64) -> Vec<Put> {
        match &self.kind {
            Kind::Scatter(s) => bits(&self.name, s, f).into_iter().enumerate().map(|(i, b)| Put { bit: Some(i), born: None, place: self.bit_place(b.front), a: b.a * all, to: [b.x, b.y], turn: b.turn, size: [b.size, b.size * b.flat], apart: true, from: [0.0; 2], lines: vec![] }).collect(),
            Kind::Stream(s) => stream(&self.name, s, f).into_iter().map(|(i, to, turn, k, born)| Put { bit: Some(i), born: Some(born), place: self.place, a: all, to, turn, size: [k, k], apart: false, from: [0.0; 2], lines: vec![] }).collect(),
            Kind::Draw { pivot, tracks, bend } => {
                let [x, y, turn, scale, show, from, to, wide, high]: [f64; 9] = std::array::from_fn(|i| tracks[i].as_ref().map_or(TRACKS[i].1, |k| curve(k, f)));
                let (a, b) = (from.clamp(0.0, 1.0), to.clamp(0.0, 1.0));
                let lines = match bend {
                    Some(bend) if tracks[5].is_none() && tracks[6].is_none() => bent(&self.shapes, bend, *pivot, f),
                    _ if a > 0.0 || b < 1.0 => self.shapes.iter().map(|p| match p.line.as_ref().map(|l| part(l, a, b, self.fine)) { None => Outlined::Told, Some(d) if d.is_empty() => Outlined::Unseen, Some(d) => Outlined::Now(d) }).collect(),
                    _ => vec![],
                };
                vec![Put { bit: None, born: None, place: self.place, a: show.clamp(0.0, 1.0) * all, to: [pivot[0] + x, pivot[1] + y], turn, size: [(scale * wide).max(0.001), (scale * high).max(0.001)],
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
            out[usize::from(matches!(p.place, Place::Face | Place::Front))].push(group(Group { m: self.on.map_or(m, |b| mul(&put(b), &m)), opacity: p.a, kids, ..Group::default() }));
        }
        out
    }

    /// It as SVG text, on one layer.
    fn text(&self, f: f64, all: f64, place: Place, goes: &dyn Goes) -> String {
        let (mut out, ahead) = (String::new(), if self.ahead() { " data-ahead=\"\"" } else { "" });
        let (own, mut then) = (self.upright(), HashMap::new());
        for mut p in self.puts(f, all).into_iter().filter(|p| p.place == place) {
            if let Some(s) = own {  // (where its mouth is, or was when the bit came out)
                let born = p.born.filter(|_| s.stay != 0.0);
                let to = *then.entry(born.map(f64::to_bits)).or_insert_with(|| goes.to(&self.goes, [s.x, s.y], born));
                p.to = [p.to[0] + to[0] - s.x, p.to[1] + to[1] - s.y];
            }
            let kids: Vec<String> = self.shapes.iter().enumerate().filter_map(|(i, s)| {
                let d = match p.lines.get(i) { None | Some(Outlined::Told) => s.told.d.clone(), Some(Outlined::Now(d)) => written(d), Some(Outlined::Unseen) => return None };
                let (t, shade) = (&s.told, s.told.shade.as_ref().map(Shade::text));
                let paint = if t.width > 0.0 { format!("fill=\"none\" stroke=\"{}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"", t.color, t.width) } else { format!("fill=\"{}\"", shade.as_ref().map_or_else(|| t.color.clone(), |(id, _)| format!("url(#{id})"))) };
                Some(format!("<path d=\"{d}\" {paint}/>{}", shade.map_or(String::new(), |(_, text)| text)))
            }).collect();
            if kids.is_empty() { continue }
            let bit = p.bit.map_or(String::new(), |i| format!("-{i}"));
            let size = if p.apart { format!("{} {}", f3(p.size[0]), f3(p.size[1])) } else { f3(p.size[0]) };
            let back = if p.bit.is_none() { format!(" translate({} {})", f3(-p.from[0]), f3(-p.from[1])) } else { String::new() };
            let about = format!("data-v2=\"effect-{}{bit}\"{ahead} opacity=\"{}\" transform=\"translate({} {}) rotate({}) scale({size}){back}\"", self.name, f3(p.a), f3(p.to[0]), f3(p.to[1]), f3(p.turn));
            // (light: each shape for itself, added to those before it. ../draw.rs)
            if self.lit { for k in kids { let _ = write!(out, "<g {about} style=\"mix-blend-mode:plus-lighter\">{k}</g>"); } }
            else { let _ = write!(out, "<g {about}>{}</g>", kids.concat()); }
        }
        if out.is_empty() || self.on.is_none() || own.is_some() { out } else { format!("<g transform=\"{}\">{out}</g>", goes.put(&self.goes)) }
    }
}

impl Shade {
    /// Its own space onto the box.
    fn at(&self) -> [f64; 6] {
        if self.kind == "radial" { return [0.5, 0.0, 0.0, 0.5, 0.5, 0.5] }
        let (x, y) = { let a = self.dir * PI / 180.0; (a.sin(), -a.cos()) };
        let h = x.abs() + y.abs();
        [x * h, y * h, -y * h, x * h, 0.5 - x * h / 2.0, 0.5 - y * h / 2.0]
    }
    /// Its name, and it as SVG.
    fn text(&self) -> (String, String) {
        let [a, b, _, _, x, y] = self.at();
        let (tag, along) = if self.kind == "radial" { ("radialGradient", String::new()) } else { ("linearGradient", format!(" x1=\"{}\" y1=\"{}\" x2=\"{}\" y2=\"{}\"", fixed(x, 6), fixed(y, 6), fixed(x + a, 6), fixed(y + b, 6))) };
        let inner = format!("{along}>{}</{tag}>", self.stops.iter().map(|(at, color, seen)| format!("<stop offset=\"{at}\" stop-color=\"{color}\" stop-opacity=\"{seen}\"/>")).collect::<String>());
        let id = format!("fx-shade-{:08x}", Chances::of(&format!("{tag}{inner}")).0);
        let whole = format!("<{tag} id=\"{id}\"{inner}");
        (id, whole)
    }
}

/// A number with so many decimals at most, as JavaScript's toFixed has them: halves (one a double holds) away from zero.
fn fixed(v: f64, digits: i32) -> f64 {
    let n = if (v * f64::from(2 << digits)).fract() == 0.0 { let k = 10f64.powi(digits); ((v.abs() * k + 0.5).floor() / k).copysign(v) } else { format!("{v:.0$}", digits as usize).parse().unwrap_or(v) };
    if n == 0.0 { 0.0 } else { n }
}
/// (JavaScript's Math.round)
fn round(v: f64) -> f64 { (v + 0.5).floor() }
/// page.html f3: a number to a thousandth, as JavaScript writes it (halves away from zero where toFixed has them so)
fn f3(v: f64) -> String { thousandth(v).to_string() }
fn thousandth(v: f64) -> f64 {
    let x = v * 1000.0;
    let r = (x + 0.5).floor();
    let n = if ((x - r).abs() - 0.5).abs() >= 1e-6 { r / 1000.0 } else { fixed(v, 3) };
    if n == 0.0 { 0.0 } else { n }
}
fn written(d: &[Seg]) -> String {
    d.iter().fold(String::new(), |mut s, q| {
        let _ = match q { Seg::M(p) => write!(s, "M{} {}", f3(p[0]), f3(p[1])), Seg::L(p) => write!(s, "L{} {}", f3(p[0]), f3(p[1])), Seg::Z => write!(s, "Z"), _ => Ok(()) };
        s
    })
}

/// What of the page says where the things effects go with are.
pub trait Goes {
    /// the matrix(..) from where it rests
    fn put(&self, on: &str) -> String;
    /// where a point drawn for it is at this frame, or was at the frame told
    fn to(&self, on: &str, p: P, then: Option<f64>) -> P;
}

/// A motion's effects for the studio's page.
pub struct Effects(Vec<Effect>);
impl Effects {
    pub fn from_json(json: &str) -> Option<Effects> { Effect::all(serde_json::from_str(json).ok()?).map(Effects) }
    pub fn ahead(&self) -> bool { self.0.iter().any(Effect::ahead) }
    /// Those of one layer (PLACES) at frame `f` of `n` as SVG.
    pub fn svg(&self, f: f64, n: f64, layer: &str, goes: &dyn Goes) -> String {
        let Some((_, place)) = PLACES.iter().find(|p| p.0 == layer) else { return String::new() };
        let all = shown(f, n);
        let drawn: Vec<_> = self.0.iter().map(|e| (e.lit, e.text(f, all, *place, goes))).filter(|d| !d.1.is_empty()).collect();
        // (light next to light is one picture, laid over the rest: added to the background itself it would be white on a bright one)
        drawn.iter().enumerate().map(|(i, (lit, s))| {
            let beside = |j: Option<usize>| j.and_then(|j| drawn.get(j)).is_some_and(|d| d.0);
            format!("{}{s}{}", if *lit && !beside(i.checked_sub(1)) { "<g style=\"isolation:isolate\">" } else { "" }, if *lit && !beside(Some(i + 1)) { "</g>" } else { "" })
        }).collect()
    }
    /// The effects of a motion of `frames` as pictures for the app (avatar-fx, ../fx.rs), which only draws them: [{ place, layer }], a layer
    /// for each of the PLACES something is at. More than a layer holds: { outline: the effect } or { many: [place, at once, in all] }.
    pub fn layers(&self, frames: f64) -> String {
        let n = round(frames);
        let times: Vec<f64> = (0..=n as usize).map(|k| k as f64).collect();
        let mut out = vec![];
        for (name, place) in PLACES {
            let (mut paints, mut told) = (Vec::<serde_json::Value>::new(), vec![]);
            for (e, t) in self.0.iter().flat_map(|e| e.traced(place, &times, n).into_iter().map(move |t| (e, t))) {
                let Some((keys, shape)) = e.told(&t, &mut paints) else { continue };
                if t.rings.iter().sum::<usize>() > FX_MOST { return serde_json::json!({ "outline": if e.label.is_empty() { &e.name } else { &e.label } }).to_string() }
                told.push((keys, shape));
            }
            let most = (0..times.len()).map(|i| told.iter().filter(|(keys, _)| keys[i]).count()).max().unwrap_or(0);
            if most > FX_MOST || told.len() > FX_ALL { return serde_json::json!({ "many": [name, most, told.len()] }).to_string() }
            if !told.is_empty() {
                let shapes: Vec<_> = told.into_iter().map(|t| t.1).collect();
                out.push(serde_json::json!({ "place": name, "layer": { "format": "avatar-fx", "version": 1, "fps": 30, "frames": n, "step": 1, "paints": paints, "shapes": shapes } }));
            }
        }
        serde_json::Value::from(out).to_string()
    }
}

/// A shape of an FX layer: at each time its numbers as the keys have them (x, y, width, height, turn, opacity; then, of an outline that
/// changes, its points), or not there.
struct Traced<'a> { shape: &'a ShapeJson, rings: Vec<usize>, /** its outline, of one moved whole */ outline: Option<Vec<f64>>, width: f64, born: Option<f64>, at: Vec<Option<Vec<f64>>> }
fn keyed_at(to: P, size: P, turn: f64, a: f64) -> Vec<f64> { vec![to[0] * 10.0, to[1] * 10.0, size[0] * 1000.0, size[1] * 1000.0, turn * 10.0, a * 100.0] }
fn thrice(p: P) -> [f64; 6] { [p[0], p[1], p[0], p[1], p[0], p[1]] }

/// A path as rings of x, y, handle in, handle out, a line's closing drawn.
fn rings_of(d: &[Seg], line: bool) -> Vec<Vec<[f64; 6]>> {
    let mut rings: Vec<Vec<[f64; 6]>> = vec![];
    for s in d {
        if let Seg::M(p) = s { rings.push(vec![thrice(*p)]); continue }
        let Some(r) = rings.last_mut() else { continue };
        let last = r.len() - 1;
        let a = [r[last][0], r[last][1]];
        let (o, i, end) = match *s {
            Seg::L(p) => { r.push(thrice(p)); continue }
            Seg::Z => { if line { let p = [r[0][0], r[0][1]]; r.push(thrice(p)) } continue }
            Seg::C(o, i, end) => (o, i, end),
            Seg::Q(q, end) => { let third = |p: P| [0, 1].map(|k| p[k] + (q[k] - p[k]) * 2.0 / 3.0); (third(a), third(end), end) }
            Seg::M(_) => continue,
        };
        r[last][4..].copy_from_slice(&o);
        r.push([end[0], end[1], i[0], i[1], end[0], end[1]]);
    }
    rings
}

impl Effect {
    /// Drawings moved whole, a tenth as large and ten times as big for the size's hundredths to be fine enough.
    fn moved<'a>(&self, s: &'a Drawn, from: P, born: Option<f64>, at: Vec<Option<Vec<f64>>>) -> Traced<'a> {
        let rings = rings_of(&s.path.d, s.told.width > 0.0);
        let outline = rings.iter().flatten().flatten().enumerate().map(|(i, v)| fixed((v - from[i % 2]) / 10.0, 4)).collect();
        Traced { shape: &s.told, rings: rings.iter().map(Vec::len).collect(), outline: Some(outline), width: s.told.width / 10.0, born, at }
    }

    /// Its shapes at one of the PLACES over the times, back to front.
    fn traced(&self, place: Place, times: &[f64], n: f64) -> Vec<Traced<'_>> {
        let all = |f: f64| shown(f, n);
        match &self.kind {
            Kind::Scatter(s) => {
                let seen: Vec<_> = times.iter().map(|f| bits(&self.name, s, *f)).collect();
                (0..seen[0].len()).filter(|i| self.bit_place(seen[0][*i].front) == place).flat_map(|i| {
                    let at: Vec<_> = seen.iter().zip(times).map(|(b, f)| { let b = &b[i]; Some(keyed_at([b.x, b.y], [b.size, b.size * b.flat], b.turn, b.a * all(*f))) }).collect();
                    self.shapes.iter().map(move |s| self.moved(s, [0.0; 2], None, at.clone()))
                }).collect()
            }
            _ if self.place != place => vec![],
            Kind::Stream(s) => {
                // (a shape each: in the place of one that was gone a bit lay under those it lies over)
                let mut row = std::collections::BTreeMap::new();
                for (k, f) in times.iter().enumerate() {
                    for (i, to, turn, size, born) in stream(&self.name, s, *f) {
                        let (at, last, _) = row.entry(i).or_insert_with(|| (vec![None; times.len()], turn, born));
                        *last = turn + 360.0 * round((*last - turn) / 360.0);
                        at[k] = Some(keyed_at(to, [size, size], *last, all(*f)));
                    }
                }
                row.into_values().flat_map(|(at, _, born)| self.shapes.iter().map(move |d| self.moved(d, [0.0; 2], (s.stay != 0.0).then_some(born), at.clone()))).collect()
            }
            Kind::Draw { pivot, tracks, bend } => {
                let puts: Vec<Put> = times.iter().flat_map(|f| self.puts(*f, all(*f))).collect();
                let heads: Vec<Vec<f64>> = puts.iter().map(|p| keyed_at(p.to, p.size, p.turn, p.a)).collect();
                let share = tracks[5].is_some() || tracks[6].is_some();
                let put = |run: &[P]| -> Vec<f64> { run.iter().flat_map(|p| thrice([0, 1].map(|k| (thousandth(p[k]) - pivot[k]) * 10.0))).collect() };
                let changing = |shape, rings, at| Traced { shape, rings, outline: None, width: shape.width, born: None, at };
                self.shapes.iter().enumerate().flat_map(|(i, s)| match &s.line {
                    Some((runs, len)) if share => runs.iter().map(|run| {  // (each run of its own: it is not there until the share comes to it)
                        let kept = line_points(run, true);
                        let at = times.iter().zip(&heads).map(|(f, head)| {
                            let [a, b] = [5, 6].map(|i| tracks[i].as_ref().map_or(TRACKS[i].1, |k| curve(k, *f)).clamp(0.0, 1.0) * len);
                            part_of(run, a, b, kept.as_deref()).map(|r| [&head[..], &put(&r)].concat())
                        }).collect();
                        changing(&s.told, vec![kept.as_ref().map_or(LINE_POINTS, Vec::len)], at)
                    }).collect(),
                    _ if bend.is_some() && !share => {
                        let kept: Vec<Vec<usize>> = s.close.iter().map(|r| enough(r)).collect();
                        let at = puts.iter().zip(&heads).map(|(p, head)| {
                            let Some(Outlined::Now(d)) = p.lines.get(i) else { return None };
                            let (points, mut first) = (points(d), 0);
                            let mut all = head.clone();
                            for (kept, run) in kept.iter().zip(&s.close) { all.extend(put(&kept.iter().map(|j| points[first + j]).collect::<Vec<_>>())); first += run.len() }
                            Some(all)
                        }).collect();
                        vec![changing(&s.told, kept.iter().map(Vec::len).collect(), at)]
                    }
                    _ => vec![self.moved(s, *pivot, None, heads.iter().cloned().map(Some).collect())],
                }).collect()
            }
        }
    }

    /// At which times it is told, and it as the layer has it; None: never seen.
    fn told(&self, t: &Traced, paints: &mut Vec<serde_json::Value>) -> Option<(Vec<bool>, serde_json::Value)> {
        // (told round the eye it is put on)
        let whole: Vec<Option<Vec<f64>>> = t.at.iter().map(|k| k.as_ref().map(|k| k.iter().enumerate().map(|(i, v)| round(v - if i < 2 { self.spot[i] * 10.0 } else { 0.0 })).collect())).collect();
        let seen = |i: Option<usize>| i.and_then(|i| whole.get(i)).and_then(Option::as_ref).is_some_and(|k| k[5] > 0.0);
        if !(0..whole.len()).any(|i| seen(Some(i))) { return None }
        let paint = match &t.shape.shade {
            Some(s) => serde_json::json!({ "g": &s.kind[..1], "at": s.at().map(|v| fixed(v, 5)), "s": s.stops }),
            None => t.shape.color.clone().into(),
        };
        let p = paints.iter().position(|q| *q == paint).unwrap_or_else(|| { paints.push(paint); paints.len() - 1 });
        let mut last: Option<&Vec<f64>> = None;
        // (clear, it is told only beside where it is seen: it fades from there)
        let keys: Vec<Option<Vec<i64>>> = whole.iter().enumerate().map(|(i, v)| {
            let v = v.as_ref().filter(|_| seen(Some(i)) || seen(i.checked_sub(1)) || seen(Some(i + 1)))?;
            let d = v.iter().enumerate().map(|(j, x)| (x - last.map_or(0.0, |l| l[j])) as i64).collect();
            last = Some(v);
            Some(d)
        }).collect();
        let mut out = serde_json::json!({ "p": p, "k": keys.iter().map(|k| k.as_ref().map_or(0.into(), |k| serde_json::json!(k))).collect::<Vec<serde_json::Value>>() });
        if self.on.is_some() { out["on"] = self.goes.clone().into() }
        if let Some(s) = self.upright() {
            out["c"] = serde_json::json!([fixed(s.x - self.spot[0], 2), fixed(s.y - self.spot[1], 2)]);
            if let Some(born) = t.born { out["f"] = born.into() }
        }
        if self.lit { out["lit"] = true.into() }
        if t.shape.width > 0.0 { out["w"] = fixed(t.width, 3).into() }
        match &t.outline { Some(b) => out["b"] = serde_json::json!(b), None => out["m"] = true.into() }
        if t.rings.len() > 1 { out["n"] = serde_json::json!(t.rings) }
        Some((keys.iter().map(Option::is_some).collect(), out))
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
        struct Head;
        impl Goes for Head { fn put(&self, _: &str) -> String { "H".into() } fn to(&self, _: &str, p: P, _: Option<f64>) -> P { p } }
        assert_eq!(fx.svg(30.0, 60.0, "back", &Head), "");
        let got = fx.svg(30.0, 60.0, "front", &Head);
        assert!(got.starts_with(r##"<g transform="H"><g data-v2="effect-line" data-ahead="" opacity="1" transform="translate(10 20) rotate(0) scale(1 2) translate(-10 -20)"><path d="M0 0L15 0"##), "{got}");
        assert_eq!([(0.03125, 4), (-0.125, 2), (1.005, 2), (-0.00001, 4)].map(|(v, d)| fixed(v, d)), [0.0313, -0.13, 1.0, 0.0]);
        assert!(got.ends_with(r##"L15 0" fill="none" stroke="#4488CC" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><path d="M0 0Q5 5 9 0Z" fill="#FFFFFF"/></g></g>"##), "{got}");
    }

    /// (between two keys the app goes straight: told every other frame, a burst was 3 px off in the frame between)
    #[test]
    fn what_the_app_is_told_is_where_it_is_in_every_frame() {
        let fx = Effects::from_json(r##"[{"name":"star","kind":"draw","layer":"body","on":"stage","shapes":[{"d":"M0 0L30 0L30 30Z","color":"#4488CC","width":0}],"pivot":[0,0],"tracks":{"x":[[0,0],[7,70],[8,0],[60,0]]}}]"##).unwrap();
        let layers: serde_json::Value = serde_json::from_str(&fx.layers(60.0)).unwrap();
        let (step, keys) = (&layers[0]["layer"]["step"], layers[0]["layer"]["shapes"][0]["k"].as_array().unwrap());
        // (a key holds what it is more than the last one, in tenths)
        let x = |f: usize| keys[..=f].iter().map(|k| k[0].as_f64().unwrap()).sum::<f64>() / 10.0;
        assert!(step == 1 && keys.len() == 61 && x(7) == 70.0 && x(8) == 0.0, "{step} {} {} {}", keys.len(), x(7), x(8));
    }
}
