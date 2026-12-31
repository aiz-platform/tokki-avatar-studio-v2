//! What a motion draws round the figure (효과: a gust, dust at the feet, confetti): effectsSvg, partLine and bitsAt of
//! tools/pose_rig_lab/page.html, by the same names. pipeline/motion_effects.py says what one may be.
use super::flat::Leaf;
use super::rig::*;
use super::svg::*;
use super::flattened;
use serde::Deserialize;
use std::collections::HashMap;
use std::f64::consts::TAU;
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

#[derive(Deserialize)]
pub(super) struct EffectJson { name: String, kind: String, #[serde(default)] layer: String, #[serde(default)] on: String, #[serde(default)] pivot: P, shapes: Vec<ShapeJson>, #[serde(default)] tracks: HashMap<String, Keys>, #[serde(default)] scatter: Option<Scatter> }
#[derive(Deserialize)]
struct ShapeJson { d: String, color: String, #[serde(default)] width: f64 }
/// Many small bits, each its own way worked out from these.
#[derive(Deserialize)]
struct Scatter { count: usize, x: f64, y: f64, left: f64, right: f64, top: f64, bottom: f64, start: f64, over: f64, gone: f64, rise: f64, fall: f64, drift: f64, flutter: f64, spin: f64, small: f64, large: f64, front: f64 }

/// A path, its paint, and (a line's) its points along it with the length so far, a run each, and its whole length.
struct Drawn { path: Path, line: Option<(Vec<Vec<(P, f64)>>, f64)> }
enum Kind { Draw { front: bool, on: Option<usize>, pivot: P, /** x, y, rotate, scale, show, from, to */ tracks: [Option<Keys>; 7] }, Scatter(Scatter) }
pub struct Effect { name: String, shapes: Vec<Drawn>, kind: Kind }
const TRACKS: [(&str, f64); 7] = [("x", 0.0), ("y", 0.0), ("rotate", 0.0), ("scale", 1.0), ("show", 1.0), ("from", 0.0), ("to", 1.0)];

struct Bit { x: f64, y: f64, turn: f64, size: f64, flat: f64, a: f64, front: bool }

/// lineOf
fn along(d: &[Seg]) -> (Vec<Vec<(P, f64)>>, f64) {
    let (mut runs, mut start, mut len): (Vec<Vec<(P, f64)>>, P, f64) = (vec![], [0.0; 2], 0.0);
    for s in d {
        if let Seg::M(p) = s { start = *p; runs.push(vec![(*p, len)]); continue }
        let Some(run) = runs.last_mut() else { continue };
        let a = run[run.len() - 1].0;
        let mut to = |p: P| { len += hyp(run[run.len() - 1].0, p); run.push((p, len)) };
        let steps = |to: &mut dyn FnMut(P), at: &dyn Fn(f64) -> P| (1..=12).for_each(|i| to(at(i as f64 / 12.0)));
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

/// partLine: the share a..b of a line
fn part((runs, len): &(Vec<Vec<(P, f64)>>, f64), a: f64, b: f64) -> D {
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

/// The same chances for a scatter each time it is drawn (the page's `chances`, its 32-bit sums).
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

/// bitsAt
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
        let shapes = e.shapes.iter().map(|s| {
            let (d, color) = (shared(&s.d).ok()?, Some(Arc::from(&*s.color)));
            let line = s.width > 0.0;
            let paint = if line { Paint { fill: Some("none".into()), stroke: color, width: Some(s.width), ..Paint::default() } } else { Paint { fill: color, ..Paint::default() } };
            Some(Drawn { line: line.then(|| along(&d)), path: Path::new(d, paint) })
        }).collect::<Option<_>>()?;
        let kind = match (&*e.kind, e.scatter) {
            ("scatter", Some(s)) => {
                if [s.x, s.y, s.left, s.right, s.top, s.bottom, s.start, s.over, s.gone, s.rise, s.fall, s.drift, s.flutter, s.spin, s.small, s.large, s.front].iter().any(|v| !(v.abs() < 1e5)) { return None }
                Kind::Scatter(s)
            }
            ("draw", _) => {
                if e.tracks.iter().any(|(ch, k)| !TRACKS.iter().any(|t| t.0 == ch) || !keyed(k)) { return None }
                let mut tracks = e.tracks;
                let on = match &*e.on { "head" => Some(HEAD), "body" => Some(TORSO), "stage" | "" => None, _ => return None };
                Kind::Draw { front: e.layer == "front", on, pivot: e.pivot, tracks: TRACKS.map(|t| tracks.remove(t.0)) }
            }
            _ => return None,
        };
        Some(Effect { name: e.name, shapes, kind })
    }

    /// The bone it goes with, if any does.
    pub fn on(&self) -> Option<usize> { match &self.kind { Kind::Draw { on, .. } => *on, Kind::Scatter(_) => None } }

    /// It at a frame: behind the figure and in front of it. `all`: how much of every effect shows.
    fn at(&self, f: f64, all: f64, put: &dyn Fn(usize) -> M) -> [Nodes; 2] {
        let mut out: [Nodes; 2] = Default::default();
        match &self.kind {
            Kind::Scatter(s) => for b in bits(&self.name, s, f) {
                let m = mul(&mul(&tr(b.x, b.y), &turned(b.turn)), &[b.size, 0.0, 0.0, b.size * b.flat, 0.0, 0.0]);
                out[usize::from(b.front)].push(group(Group { m, opacity: b.a * all, kids: self.shapes.iter().map(|p| Node::Path(p.path.clone())).collect(), ..Group::default() }));
            },
            Kind::Draw { front, on, pivot: [px, py], tracks } => {
                let [x, y, rotate, scale, show, from, to]: [f64; 7] = std::array::from_fn(|i| tracks[i].as_ref().map_or(TRACKS[i].1, |k| curve(k, f)));
                let (a, b) = (from.clamp(0.0, 1.0), to.clamp(0.0, 1.0));
                let kids: Nodes = self.shapes.iter().map(|p| Node::Path(match &p.line { Some(l) if a > 0.0 || b < 1.0 => Path { d: part(l, a, b), ..p.path.clone() }, _ => p.path.clone() })).collect();
                let k = scale.max(0.001);
                let m = mul(&mul(&tr(px + x, py + y), &turned(rotate)), &mul(&[k, 0.0, 0.0, k, 0.0, 0.0], &tr(-px, -py)));
                out[usize::from(*front)].push(group(Group { m: on.map_or(m, |b| mul(&put(b), &m)), opacity: show.clamp(0.0, 1.0) * all, kids, ..Group::default() }));
            }
        }
        out
    }
}

/// All of a motion's effects at a frame, as shapes: behind the figure, and in front of it. `put`: from where a bone rests
/// to where it is.
pub fn shapes(list: &[Effect], f: f64, frames: f64, put: &dyn Fn(usize) -> M) -> [Vec<Leaf>; 2] {
    let all = (f / EFFECT_IN).min((frames - f) / EFFECT_OUT).clamp(0.0, 1.0);
    let mut out: [Vec<Leaf>; 2] = Default::default();
    if all <= 0.0 { return out }
    for e in list { for (to, nodes) in out.iter_mut().zip(e.at(f, all, put)) { to.extend(flattened(&nodes)) } }
    out
}
