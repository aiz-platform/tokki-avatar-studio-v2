//! The studio's checks of the clothes read off the shapes themselves (feature "check": not in the apps). No picture is drawn at
//! 40 px a unit and no browser is opened, so every frame of every motion can be looked at. Two of them:
//! - the outline (tools/pose_rig_lab/outline_check.py `check`: 꺾임, 각진 곡선, 턱, 틈, 조각), what shows of the outfit as one shape;
//! - a jump (motion_check.js `mcShapes`, `mcSwaps`: 튐), the picture changing wide at one instant, whatever made it.
//! What it does not look for yet: docs/parts-v2.md 「Rust 점검」.
use super::bend::{hip_turn, lift_of, TorsoMove, LIFT_TURN};
use super::check_bare::{self, Rest, Seen, BARE};
use super::flat::{grow, lines_by, Area, Flat, Leaf};
use super::*;
use i_overlay::core::{fill_rule::FillRule, overlay_rule::OverlayRule};
use i_overlay::float::single::SingleFloatOverlay;
use serde::Serialize;
use std::collections::{BTreeMap, HashSet};
use std::sync::{atomic::{AtomicUsize, Ordering}, Mutex, OnceLock};

// outline_check.py's, in lab units
pub const STEP_ALONG: f64 = 0.0125;
pub const SHORT: isize = 44; // TURN_SHORT, in steps
const LONG: isize = 120; // TURN_LONG
const ARM_MAX: isize = 480;
const MIN_TURN: f64 = 2.0;
pub const CORNER: f64 = 35.0;
const SAME_TURN: f64 = 0.7; // POINT_RATIO
const FIT_TOL: f64 = 0.1;
const STEP: f64 = 1.0;
const SMALL: f64 = 4.0; // GAP, SPECK
const CRUMB: f64 = 0.02;
const HAIR: f64 = 0.02; // a gap or a piece this thin over its length is not drawn at all
const HIDDEN: f64 = 0.075; // HIDDEN_PX
const SKIN_GRID: usize = 40; // points across a hole, each way
const FACET_RUN: usize = 3;
const FACET_GAP: f64 = 3.0;
/// two pieces side by side leave a slit between them no wider than twice this (a pixel of outline_check.py's): closed, it is not seen
const SLIT: f64 = 0.0125;
/// what is as clear as this over the outfit (the thin line round the body) hides nothing of it
const CLEAR: f64 = 0.2;

// the small pictures a jump is looked for in
const PX: f64 = 2.0;
const W: usize = 400;
const H: usize = 560;
const SEEN: u32 = 48; // colours this far apart (RGB summed) differ
/// motion_check.js MC.SHAPE less a pixel: these pictures' edges are not soft, a jump is up to so much narrower in them
const JUMP: f64 = 2.0;
const KEPT: f64 = 6.0; // MC.KEPT
const HALVES: usize = 7; // a frame cut in two this many times: 1/128
const ROUGH: f64 = 0.12; // how far a curve may be off there
/// poses alike within this (degrees; motion_check.js MC.ALIKE) and half a unit have one outline looked at
const ALIKE: f64 = 4.0;

#[derive(Clone, Debug, Default, Serialize)]
pub struct Found {
    pub kind: &'static str,
    pub at: P,
    /// degrees (꺾임), corners (각진 곡선), length (턱), area (틈, 조각), width (튐)
    pub size: f64,
    /// how far the edge goes off its line (꺾임)
    #[serde(skip_serializing_if = "Option::is_none")]
    pub off: Option<f64>,
    /// a jump the user left as it is, why (motion_check.js mcShapeKept)
    #[serde(skip_serializing_if = "Option::is_none")]
    pub kept: Option<&'static str>,
    /// a gap or a piece that an arm by the body or a hand over it makes: looked at in a pose, and in a motion only come and gone
    #[serde(skip)]
    pub passing: bool,
}

// ---- the outline

pub struct Piece { /** of the body's colour */ pub skin: bool, pub bone: Option<Arc<str>>, pub area: Area, pub around: [f64; 4] }
/// What shows of the outfit, all of it as if nothing lay over it, and its pieces back to front with what lies between.
pub struct Shown { pub visible: Area, pub alone: Area, pub pieces: Vec<Piece> }

pub fn put(a: &Area, b: &Area, rule: OverlayRule) -> Area { a.overlay(b, rule, FillRule::NonZero).into_iter().flatten().collect() }
pub fn signed(r: &[P]) -> f64 { (0..r.len()).map(|i| { let (p, q) = (r[i], r[(i + 1) % r.len()]); p[0] * q[1] - p[1] * q[0] }).sum::<f64>() / 2.0 }
fn length(r: &[P]) -> f64 { (0..r.len()).map(|i| hyp(r[i], r[(i + 1) % r.len()])).sum() }
pub fn inside(a: &Area, p: P) -> bool {
    let mut turns = 0;
    for r in a {
        for (i, u) in r.iter().enumerate() {
            let v = r[(i + 1) % r.len()];
            if (u[1] <= p[1]) != (v[1] <= p[1]) && u[0] + (p[1] - u[1]) / (v[1] - u[1]) * (v[0] - u[0]) > p[0] { turns += if v[1] > u[1] { 1 } else { -1 } }
        }
    }
    turns != 0
}

fn shown(leaves: &[Leaf]) -> Shown {
    let (mut visible, mut alone, mut pieces) = (Area::new(), Area::new(), Vec::new());
    let (mut run, mut run_ours) = (Area::new(), true);
    let mut close = |run: &mut Area, ours: bool, visible: &mut Area| {
        let r = std::mem::take(run);
        if r.is_empty() { return }
        if ours { alone.extend(r.iter().cloned()); *visible = put(visible, &r, OverlayRule::Union) } else if !visible.is_empty() { *visible = put(visible, &r, OverlayRule::Difference) }
    };
    for l in leaves {
        let ours = l.of_outfit();
        // (the outfit's own lines run along its edge, half past it: not its cloth)
        if if ours { l.line.is_some() } else { l.alpha < CLEAR } { continue }
        let area = l.area();
        if area.is_empty() { continue }
        if ours != run_ours { close(&mut run, run_ours, &mut visible); run_ours = ours }
        run.extend(area.iter().cloned());
        pieces.push(Piece { skin: l.rgb().is_none(), bone: l.what().filter(|_| ours).map(Arc::from), around: bounds(area.iter().flatten().copied()), area });
    }
    close(&mut run, run_ours, &mut visible);
    let alone = put(&alone, &Area::new(), OverlayRule::Subject);
    let visible = grow(&grow(&visible, SLIT), -SLIT);
    Shown { visible, alone, pieces }
}

/// A closed edge at even steps (not smoothed, as outline_check.py's is of its pixels: there are none).
pub struct Edge(Vec<P>);
impl Edge {
    pub fn of(r: &[P]) -> Edge {
        let mut along = vec![0.0];
        for i in 0..r.len() { along.push(along[i] + hyp(r[i], r[(i + 1) % r.len()])) }
        let n = ((along[r.len()] / STEP_ALONG) as usize).max(80);
        let mut j = 0;
        Edge((0..n).map(|k| {
            let t = along[r.len()] * k as f64 / n as f64;
            while along[j + 1] < t { j += 1 }
            mix(r[j], r[(j + 1) % r.len()], (t - along[j]) / (along[j + 1] - along[j]).max(1e-12))
        }).collect())
    }
    pub fn n(&self) -> isize { self.0.len() as isize }
    pub fn at(&self, i: isize) -> P { self.0[i.rem_euclid(self.n()) as usize] }
    /// degrees it turns at i, read w steps each way
    pub fn turn(&self, i: isize, w: isize) -> f64 {
        let (a, b, c) = (self.at(i - w), self.at(i), self.at(i + w));
        let (u, v) = ([b[0] - a[0], b[1] - a[1]], [c[0] - b[0], c[1] - b[1]]);
        (u[0] * v[1] - u[1] * v[0]).atan2(u[0] * v[0] + u[1] * v[1]).to_degrees()
    }
    /// how far it goes off the straight from a to b
    fn off(&self, a: isize, b: isize) -> f64 {
        let (s, e) = (self.at(a), self.at(b));
        let (d, l) = ([e[0] - s[0], e[1] - s[1]], hyp(s, e));
        (a..=b).map(|i| { let q = self.at(i); if l < 1e-9 { hyp(q, s) } else { ((q[0] - s[0]) * d[1] - (q[1] - s[1]) * d[0]).abs() / l } }).fold(0.0, f64::max)
    }
    /// a point beside it at i, this far off the shape (below 0: in it)
    pub fn beside(&self, i: isize, far: f64) -> P {
        let (a, b, q) = (self.at(i - 2), self.at(i + 2), self.at(i));
        let l = hyp(a, b).max(1e-9);
        [q[0] + (b[1] - a[1]) / l * far, q[1] - (b[0] - a[0]) / l * far]
    }
}

pub struct Point { pub i: isize, pub turn: f64, hidden: bool, pub off: f64 }

/// Where the edge turns at a point (outline_check.py `points`).
pub fn points(e: &Edge, s: &Shown) -> Vec<Point> {
    let n = e.n();
    let short: Vec<f64> = (0..n).map(|i| e.turn(i, SHORT)).collect();
    let much = |i: isize| short[i.rem_euclid(n) as usize].abs();
    let mut out = vec![];
    for i in 0..n {
        let t = short[i as usize];
        if t.abs() < MIN_TURN || (i - SHORT..i).any(|k| much(k) >= t.abs()) || (i + 1..=i + SHORT).any(|k| much(k) > t.abs()) { continue }
        let point = |over: f64| t.signum() == over.signum() && t.abs() >= SAME_TURN * over.abs();
        if !point(e.turn(i, LONG)) { continue }
        let mut arm = LONG;
        while arm * 2 <= ARM_MAX && arm * 2 < n / 3 && e.off(i - arm * 2, i) <= FIT_TOL / 2.0 && e.off(i, i + arm * 2) <= FIT_TOL / 2.0 { arm *= 2 }
        if arm > LONG && !point(e.turn(i, arm)) { continue }
        let off = e.off(i - arm, i + arm);
        if off < FIT_TOL { continue }
        out.push(Point { i, turn: t.abs(), hidden: (-LONG..=LONG).step_by(6).any(|d| inside(&s.alone, e.beside(i + d, HIDDEN))), off });
    }
    out
}

fn top_at(s: &Shown, q: P) -> Option<&Piece> {
    s.pieces.iter().rev().find(|p| q[0] >= p.around[0] && q[0] <= p.around[2] && q[1] >= p.around[1] && q[1] <= p.around[3] && inside(&p.area, q))
}
/// Whose the topmost piece at a point is (none: nothing's, or not the outfit's).
pub fn bone_at(s: &Shown, q: P) -> Option<Arc<str>> { top_at(s, q).and_then(|p| p.bone.clone()) }
/// A hole in the outfit that is the body's skin going on into a bare arm's: one colour, no hole to the eye (a neckline by a bare
/// shoulder). Skin with cloth all round it is one.
fn skin_on(r: &[P], e: &Edge, s: &Shown) -> bool {
    let (b, ring) = (bounds(r.iter().copied()), vec![r.to_vec()]);
    let at = |k: usize, lo: f64, hi: f64| lo + (hi - lo) * (k as f64 + 0.5) / SKIN_GRID as f64;
    let skin = |q: P| top_at(s, q).is_some_and(|p| p.skin);
    let within: Vec<bool> = (0..SKIN_GRID * SKIN_GRID).map(|k| [at(k % SKIN_GRID, b[0], b[2]), at(k / SKIN_GRID, b[1], b[3])]).filter(|&q| inside(&ring, q)).map(skin).collect();
    let of = |n: usize, all: usize| n as f64 / all.max(1) as f64;
    of(within.iter().filter(|s| **s).count(), within.len()) > 0.95 && of((0..e.n()).filter(|&i| skin(e.beside(i, -HIDDEN))).count(), e.n() as usize) > 0.05
}
/// bones whose pieces meet at their joints: a gap among them is the drawing's own
const CHAINS: [&[&str]; 4] = [&["upperL", "foreL"], &["upperR", "foreR"], &["torso", "pelvis", "thighL", "calfL"], &["torso", "pelvis", "thighR", "calfR"]];

/// It turns in where two bones' pieces meet: a corner as drawn (outline_check.py `joint`).
fn joint(e: &Edge, i: isize, s: &Shown) -> bool {
    let across = mix(e.at(i - SHORT), e.at(i + SHORT), 0.5);
    if hyp(across, e.at(i)) < FIT_TOL / 2.0 || inside(&s.visible, across) { return false } // (hardly in: a kink)
    let bone = |i: isize| bone_at(s, e.beside(i, -HIDDEN));
    matches!((bone(i - SHORT), bone(i + SHORT)), (Some(a), Some(b)) if a != b)
}

fn outline(s: &Shown) -> Vec<Found> {
    let mut out = vec![];
    for r in &s.visible {
        let (hole, size) = (signed(r) < 0.0, signed(r).abs());
        if size <= SMALL {
            if size < CRUMB || 2.0 * size / length(r) < HAIR { continue }
            let e = Edge::of(r);
            if hole && skin_on(r, &e, s) { continue }
            let passing = if hole {
                let round: HashSet<Option<Arc<str>>> = (0..e.n()).step_by(4).map(|i| bone_at(s, e.beside(i, -HIDDEN))).collect();
                !CHAINS.iter().any(|c| round.iter().all(|b| b.as_deref().is_some_and(|b| c.contains(&b))))
            } else {
                // (the outfit seen between things drawn over it: HIDDEN_PIECE)
                let hidden = (0..e.n()).filter(|&i| inside(&s.alone, e.beside(i, HIDDEN))).count() as isize;
                if hidden * 2 > e.n() { continue }
                hidden * 10 > e.n()
            };
            let mid = r.iter().fold([0.0; 2], |m, p| [m[0] + p[0] / r.len() as f64, m[1] + p[1] / r.len() as f64]);
            out.push(Found { kind: if hole { "틈" } else { "조각" }, at: mid, size, passing, ..Found::default() });
            continue;
        }
        let e = Edge::of(r);
        let points = points(&e, s);
        let mut run: Vec<(isize, Found)> = vec![];
        let close = |run: &mut Vec<(isize, Found)>, out: &mut Vec<Found>| {
            if run.len() >= FACET_RUN { out.push(Found { kind: "각진 곡선", at: run[run.len() / 2].1.at, size: run.len() as f64, ..Found::default() }) } else { out.extend(run.iter().map(|x| x.1.clone())) }
            run.clear();
        };
        for p in points.iter().filter(|p| !p.hidden && p.turn < CORNER && !joint(&e, p.i, s)) {
            if run.last().is_some_and(|l| (p.i - l.0) as f64 * STEP_ALONG > FACET_GAP) { close(&mut run, &mut out) }
            run.push((p.i, Found { kind: "꺾임", at: e.at(p.i), size: p.turn, off: Some(p.off), ..Found::default() }));
        }
        close(&mut run, &mut out);
        let open: Vec<isize> = points.iter().filter(|p| !p.hidden).map(|p| p.i).collect();
        for (k, &a) in open.iter().enumerate() {
            let gap = (open[(k + 1) % open.len()] - a).rem_euclid(e.n());
            if gap > 0 && gap as f64 * STEP_ALONG < STEP { out.push(Found { kind: "턱", at: e.at(a + gap / 2), size: gap as f64 * STEP_ALONG, ..Found::default() }) }
        }
    }
    out
}

// ---- a jump

type Picture = Vec<[u8; 3]>;
/// A clip as the pixels it leaves, within a box of the picture.
#[derive(Clone)]
struct Mask { on: Arc<Vec<bool>>, around: [usize; 4] }
/// The frame painted small, straight from the nodes: a clip is a mask, no shape is cut by another (flat.rs does, for four times as long).
struct Painter<'a> { to: Picture, flat: Flat<'a>, names: &'a HashMap<Name, Arc<Clip>>, across: Vec<(f64, i32)> }

/// The pixels in the rings, a row's run at a time.
pub fn runs(rings: &[Vec<P>], evenodd: bool, within: [usize; 4], px: f64, across: &mut Vec<(f64, i32)>, mut put: impl FnMut(usize, usize, usize)) {
    struct Side { from: f64, to: f64, x: f64, lean: f64, way: i32 }
    let mut sides: Vec<Side> = rings.iter().flat_map(|r| (0..r.len()).map(move |i| (r[i], r[(i + 1) % r.len()]))).filter(|(p, q)| p[1] != q[1] && p.iter().chain(q).all(|v| v.is_finite()))
        .map(|(p, q)| { let (u, v, way) = if p[1] < q[1] { (p, q, 1) } else { (q, p, -1) }; Side { from: u[1] * px, to: v[1] * px, x: u[0] * px, lean: (v[0] - u[0]) / (v[1] - u[1]), way } }).collect();
    sides.sort_by(|a, b| a.from.total_cmp(&b.from));
    let Some(first) = sides.first() else { return };
    let top = first.from.floor().max(within[1] as f64) as usize;
    let bottom = sides.iter().map(|s| s.to).fold(0.0, f64::max).ceil().min(within[3] as f64) as usize;
    let (mut next, mut live) = (0, Vec::<usize>::new());
    for y in top..bottom {
        let v = y as f64 + 0.5;
        while next < sides.len() && sides[next].from <= v { live.push(next); next += 1 }
        live.retain(|&i| sides[i].to > v);
        across.clear();
        across.extend(live.iter().map(|&i| { let s = &sides[i]; (s.x + (v - s.from) * s.lean, s.way) }));
        across.sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
        let mut turns = 0;
        for k in 0..across.len().saturating_sub(1) {
            turns += across[k].1;
            if if evenodd { k % 2 == 1 } else { turns == 0 } { continue }
            let from = (across[k].0 - 0.5).ceil().max(within[0] as f64) as usize;
            let to = (across[k + 1].0 - 0.5).ceil().clamp(0.0, within[2] as f64) as usize;
            if from < to { put(y, from, to) }
        }
    }
}

impl Painter<'_> {
    fn rings(d: &[Seg], m: &M) -> Vec<(Vec<P>, bool)> { lines_by(d, m, ROUGH) }
    fn fill(&mut self, rings: &[Vec<P>], evenodd: bool, colour: Option<[f32; 3]>, alpha: f64, mask: &Option<Mask>) {
        let c = colour.unwrap_or([0.97, 0.82, 0.72]).map(|v| (v * 255.0) as u8); // (None: the body's skin, any one colour)
        let (to, k) = (&mut self.to, (alpha * 256.0) as u32);
        let around = mask.as_ref().map_or([0, 0, W, H], |m| m.around);
        runs(rings, evenodd, around, PX, &mut self.across, |y, from, end| for x in from..end {
            if mask.as_ref().is_some_and(|m| !m.on[(y - around[1]) * (around[2] - around[0]) + x - around[0]]) { continue }
            let p = &mut to[y * W + x];
            if k >= 254 { *p = c } else { for h in 0..3 { p[h] = ((p[h] as u32 * (256 - k) + c[h] as u32 * k) >> 8) as u8 } }
        });
    }
    fn clip(&mut self, c: &Clip, m: &M, under: Option<&Mask>) -> Mask {
        let most = under.map_or([0, 0, W, H], |m| m.around);
        let shapes: Vec<(Vec<Vec<P>>, bool)> = c.shapes.iter().map(|(d, own, evenodd)| (Self::rings(d, &mul(m, own)).into_iter().map(|l| l.0).collect(), *evenodd)).collect();
        let b = bounds(shapes.iter().flat_map(|s| s.0.iter().flatten().copied()));
        let px = |v: f64, k: usize| (v * PX).clamp(most[k] as f64, most[k + 2] as f64);
        let around = [px(b[0], 0).floor() as usize, px(b[1], 1).floor() as usize, px(b[2], 0).ceil() as usize, px(b[3], 1).ceil() as usize];
        if around[0] >= around[2] || around[1] >= around[3] { return Mask { on: Arc::new(vec![]), around: [0; 4] } }
        let wide = around[2] - around[0];
        let mut on = vec![false; wide * (around[3] - around[1])];
        for (rings, evenodd) in &shapes {
            runs(rings, *evenodd, around, PX, &mut self.across, |y, from, to| {
                let row = &mut on[(y - around[1]) * wide + from - around[0]..(y - around[1]) * wide + to - around[0]];
                match under {
                    Some(u) => { let at = (y - u.around[1]) * (u.around[2] - u.around[0]) + from - u.around[0]; for (o, w) in row.iter_mut().zip(&u.on[at..]) { *o |= *w } }
                    None => row.fill(true),
                }
            });
        }
        let mask = Mask { on: Arc::new(on), around };
        match &c.and { Some(and) => self.clip(and, m, Some(&mask)), None => mask }
    }
    fn paint(&mut self, nodes: &[Node], m: &M, fill: &Arc<str>, alpha: f64, mask: &Option<Mask>) {
        for n in nodes {
            match n {
                Node::Path(p) => {
                    let (mm, paint, a) = (mul(m, &p.m), &p.paint, alpha * p.paint.opacity.unwrap_or(1.0));
                    if a < 0.02 { continue }
                    let rings = Self::rings(&p.d, &mm);
                    let own = paint.fill.as_ref().unwrap_or(fill);
                    if &**own != "none" { self.fill(&rings.iter().map(|l| l.0.clone()).collect::<Vec<_>>(), paint.evenodd, flat::rgb(own), a * paint.fill_opacity.unwrap_or(1.0), mask) }
                    if let Some(c) = paint.stroke.as_ref().filter(|c| &***c != "none") {
                        let half = paint.width.unwrap_or(1.0) * (mm[0] * mm[3] - mm[1] * mm[2]).abs().sqrt() / 2.0;
                        let sides = rings.iter().flat_map(|(r, closed)| (0..r.len() - usize::from(!closed)).map(move |i| (r[i], r[(i + 1) % r.len()]))).filter(|(u, v)| hyp(*u, *v) > 1e-9);
                        let line: Vec<Vec<P>> = sides.map(|(u, v)| { let k = half / hyp(u, v); let d = [(v[0] - u[0]) * k, (v[1] - u[1]) * k]; vec![[u[0] - d[1], u[1] + d[0]], [v[0] - d[1], v[1] + d[0]], [v[0] + d[1], v[1] - d[0]], [u[0] + d[1], u[1] - d[0]]] }).collect();
                        self.fill(&line, false, flat::rgb(c), a * paint.stroke_opacity.unwrap_or(1.0), mask);
                    }
                }
                Node::Group(g) => {
                    let a = alpha * g.opacity;
                    if a < 0.02 { continue }
                    if g.mask.is_some() { // (few: worked out as shapes)
                        let one = svg::at(m, vec![Node::Group(Box::new(Group { fill: g.fill.clone().or(Some(fill.clone())), opacity: a, ..(**g).clone() }))]);
                        for l in self.flat.shapes(&[one]) { self.fill(&l.area(), false, l.rgb(), l.alpha, mask) }
                        continue;
                    }
                    let mm = mul(m, &g.m);
                    let clip = match &g.clip { Some(ClipRef::Here(c)) => Some(c.clone()), Some(ClipRef::Named(n)) => self.names.get(n).cloned(), None => None };
                    let cut = clip.map(|c| self.clip(&c, &mm, mask.as_ref())).or_else(|| mask.clone());
                    if cut.as_ref().is_some_and(|c| c.on.is_empty()) { continue }
                    self.paint(&g.kids, &mm, g.fill.as_ref().unwrap_or(fill), a, &cut);
                }
                Node::Ring { .. } => {} // (a hair of a line, never as wide as a jump)
            }
        }
    }
}

/// The widest square that is of another colour in the two, in lab units, and its middle.
fn apart(a: &Picture, b: &Picture) -> (f64, P) {
    let (mut row, mut best, mut at) = (vec![0u16; W + 1], 0u16, [0.0; 2]);
    for (y, (p, q)) in a.chunks_exact(W).zip(b.chunks_exact(W)).enumerate() {
        if p == q { row.fill(0); continue }
        let mut diag = 0;
        for x in 0..W {
            let up = row[x + 1];
            let differs = p[x] != q[x] && p[x].iter().zip(&q[x]).map(|(u, v)| u.abs_diff(*v) as u32).sum::<u32>() > SEEN;
            row[x + 1] = if differs { 1 + diag.min(up).min(row[x]) } else { 0 };
            if row[x + 1] > best { best = row[x + 1]; at = [(x as f64 + 1.0 - best as f64 / 2.0) / PX, (y as f64 + 1.0 - best as f64 / 2.0) / PX] }
            diag = up;
        }
    }
    (best as f64 / PX, at)
}

// ---- an outfit

/// their bands at the knee are left as they are, below KNEE_BANDS
const BANDED: [&str; 2] = ["socks/setup052", "socks/socks004"];
const KNEE_BANDS: f64 = 190.0;
/// motion_check.js MC_KNEES
const KNEES: [&str; 3] = ["setup006", "setup044", "setup057"];

/// a shin's length, near enough
const SHIN: f64 = 28.0;
/// the pose the clothes are drawn in
const REST: &str = "베이직";

struct Look<'a> { kit: &'a Kit, worn: Wearing, head: &'a Nodes, banded: bool, knees: bool, /** its bare legs are looked at for slits */ legs: bool, /** the top at rest (안쪽 꺾임) */ rest: Option<Rest> }
impl Look<'_> {
    fn leaves(&self, s: &State) -> (Vec<Leaf>, Option<TorsoMove>, Worlds) {
        let (mut d, w) = draw::draw(self.kit, &self.worn.outfit, s);
        // (the body's own skin known by its name)
        for n in d.runs.iter_mut().flatten() { if let Node::Group(g) = n { if g.mark.as_deref() == Some("data-skin=\"body\"") { g.what = Some(BARE.into()) } } }
        let mut f = Flat::new(&d.names);
        let mut all: Vec<Leaf> = d.runs[..2].iter().flat_map(|r| f.shapes(r)).collect();
        all.extend(f.shapes(&[svg::at(&w[HEAD], self.head.clone())]));
        all.extend(f.shapes(&d.runs[2]));
        (all, d.bend, w)
    }
    fn outline(&self, s: &State) -> Vec<Found> {
        let (leaves, bend, w) = self.leaves(s);
        let shown = shown(&leaves);
        let mut out = outline(&shown);
        let arms = [0, 1].map(|s| { let a = &self.kit.arms[s]; [ap(&w[upper(s)], self.kit.rig.pivots[upper(s)]), ap(&w[fore(s)], a.elbow), ap(&w[fore(s)], a.hand)] });
        let legs = [0, 1].map(|s| { let [hip, knee] = [thigh(s), calf(s)].map(|b| self.kit.rig.pivots[b]); [ap(&w[thigh(s)], hip), ap(&w[calf(s)], knee), ap(&w[calf(s)], [knee[0], knee[1] + SHIN])] });
        out.extend(check_bare::bare(&leaves, &Seen { arms, legs: self.legs.then_some(legs), torso: w[TORSO], cx: self.kit.rig.cx(), top: self.worn.outfit.top.is_some() }));
        if let Some(rest) = &self.rest { out.extend(check_bare::inner(&leaves, &shown, rest, &|q| match &bend { Some(m) => m.go(q), None => ap(&w[TORSO], q) })) }
        out
    }
    fn picture(&self, s: &State) -> Picture {
        let (d, w) = draw::draw(self.kit, &self.worn.outfit, s);
        let mut p = Painter { to: vec![[97; 3]; W * H], flat: Flat::new(&d.names), names: &d.names, across: vec![] };
        let black = Arc::from("black");
        for (nodes, m) in [(&d.runs[0], &ID), (&d.runs[1], &ID), (self.head, &w[HEAD]), (&d.runs[2], &ID)] { p.paint(nodes, m, &black, 1.0, &None) }
        p.to
    }
    /// mcShapeKept
    fn kept(&self, a: &State, b: &State, at: P, width: f64) -> Option<&'static str> {
        if (width < KEPT || self.knees) && self.lifts(a, b) { Some("긴바지로 다리를 드는 순간") } else if width < KEPT && self.banded && at[1] > KNEE_BANDS { Some("줄무늬 양말의 무릎") } else { None }
    }
    /// A leg going up in long trousers between two moments.
    fn lifts(&self, a: &State, b: &State) -> bool {
        let Some(l) = self.worn.outfit.legs.as_ref().map(|l| &l.skin).filter(|l| l.sides.is_some()) else { return false };
        let w = [a, b].map(|s| draw::placed(self.kit, &self.worn.outfit, s).1);
        (0..2).any(|s| {
            let r = l.sides.as_ref().expect("asked");
            let long = r.out[s].last().is_some_and(|q| q.0 as f64 > r.knee[s]);
            let [up, turned] = [w.each_ref().map(|w| lift_of(&self.kit.rig, w, l, s) > KNEE_LIFT), w.each_ref().map(|w| hip_turn(w, s) >= LIFT_TURN)].map(|[a, b]| a != b);
            long && up && !turned
        })
    }
    /// Every jump from one frame to the next: a half of the time in which the picture changes wide is cut in two again, and what
    /// still does within 1/128 of a frame is no movement.
    fn jumps(&self, m: &Motion, from: f64, a: &Arc<Picture>, b: &Arc<Picture>, out: &mut Vec<Found>) {
        let mut todo = vec![(from, a.clone(), from + 1.0, b.clone(), 0)];
        while let Some((x, p, y, q, cut)) = todo.pop() {
            let (width, at) = apart(&p, &q);
            if width < JUMP { continue }
            if cut == HALVES {
                out.push(Found { kind: "튐", at, size: width, kept: self.kept(&self.kit.rig.state(m, x), &self.kit.rig.state(m, y), at, width), ..Found::default() });
                continue;
            }
            let mid = (x + y) / 2.0;
            let r = Arc::new(self.picture(&self.kit.rig.state(m, mid)));
            todo.push((x, p, mid, r.clone(), cut + 1));
            todo.push((mid, r, y, q, cut + 1));
        }
    }
}

/// How alike two poses are taken for one.
fn pose_of(s: &State) -> String {
    let (deg, lab, tenth) = (|v: f64| (v / ALIKE).round() as i64, |v: f64| (v * 2.0).round() as i64, |v: f64| (v * 8.0).round() as i64);
    let shown = |x: &Option<(Vec<usize>, f64)>| x.as_ref().map(|x| (x.0.clone(), tenth(x.1)));
    format!("{:?}{:?}{:?}{:?}{:?}{:?}", s.angles.map(deg), s.offsets.map(|o| o.map(|o| o.map(lab))), shown(&s.front), shown(&s.raised), s.foot.map(tenth), s.order)
}

#[derive(Deserialize)]
struct Asked { kit: serde_json::Value, head: String, #[serde(default)] rules: HashMap<String, [f64; 2]>, outfits: Vec<AskedOutfit> }
#[derive(Deserialize)]
struct AskedOutfit { id: String, items: Vec<serde_json::Value>, #[serde(default)] poses: BTreeMap<String, PosedJson>, /** these motions alone, and no pose (none: all) */ #[serde(default)] only: Option<Vec<String>> }
/// What was found of one kind in a pose, or in a motion: how often, and where it was worst.
#[derive(Debug, Serialize)]
pub struct Line { pub id: String, #[serde(skip_serializing_if = "Option::is_none")] pub pose: Option<String>, #[serde(skip_serializing_if = "Option::is_none")] pub motion: Option<String>, #[serde(skip_serializing_if = "Option::is_none")] pub frame: Option<usize>, pub times: usize, #[serde(flatten)] pub found: Found }
#[derive(Serialize)]
pub struct Told { pub outfits: usize, pub poses: usize, pub frames: usize, pub outlines: usize, pub found: Vec<Line> }

/// How bad: a small step is worse the shorter it is only by its kinks, so the first stands for all.
fn weight(f: &Found) -> f64 { match f.kind { "턱" => 0.0, _ => f.off.unwrap_or(f.size) } }

/// tools/pose_rig_lab/engine_check.js's file looked through, on so many threads (`motions`: these alone).
pub fn run(asked: &[u8], threads: usize, motions: &[String]) -> Result<Told, EngineError> {
    let asked: Asked = told(asked)?;
    let mut kit = Kit::from_json(asked.kit.to_string().as_bytes())?;
    kit.rig.ranged(&asked.rules).map_err(|e| bad(&e))?; // (as the page has them: none, every joint is free)
    let (kit, head) = (Arc::new(kit), read(&asked.head).ok_or_else(|| bad("the head's drawing"))?);
    let names: Vec<&String> = kit.rig.motions.keys().filter(|n| motions.is_empty() || motions.contains(n)).collect();
    let looks: Vec<OnceLock<Result<Look, EngineError>>> = asked.outfits.iter().map(|_| OnceLock::new()).collect();
    let look = |i: usize| looks[i].get_or_init(|| {
        let files: Vec<Vec<u8>> = asked.outfits[i].items.iter().map(|v| v.to_string().into_bytes()).collect();
        let mut look = Look { kit: &kit, worn: Wearing::shown(&kit, &files.iter().map(|f| &f[..]).collect::<Vec<_>>(), Some(true))?, head: &head, banded: asked.outfits[i].items.iter().any(|v| v["id"].as_str().is_some_and(|id| BANDED.contains(&id))), knees: KNEES.iter().any(|k| asked.outfits[i].id.ends_with(k)), legs: !asked.outfits[i].id.starts_with("top/"), rest: None };
        if let Some(p) = asked.outfits[i].poses.get(REST) { let (leaves, _, w) = look.leaves(&kit.rig.posed(p).map_err(|e| bad(&e))?); look.rest = Some(Rest::of(&leaves, &w[TORSO])) }
        Ok(look)
    });
    // (an outfit's poses, or one motion in it: a job. Which frames' outlines are looked at is the same each time)
    let jobs = asked.outfits.len() * (names.len() + 1);
    let picked: Vec<OnceLock<Vec<Vec<usize>>>> = asked.outfits.iter().map(|_| OnceLock::new()).collect();
    let (next, told, failed) = (AtomicUsize::new(0), Mutex::new((vec![], [0usize; 3])), Mutex::new(None));
    std::thread::scope(|scope| for _ in 0..threads.max(1) { scope.spawn(|| loop {
        let job = next.fetch_add(1, Ordering::Relaxed);
        if job >= jobs { break }
        let (i, k) = (job / (names.len() + 1), job % (names.len() + 1));
        if k == 0 { eprintln!("outfit {} {}", i + 1, asked.outfits[i].id) } // (how far: engine_check.py)
        let asks = |n: usize| asked.outfits[i].only.as_ref().is_none_or(|o| o.contains(names[n]));
        if if k == 0 { asked.outfits[i].only.is_some() } else { !asks(k - 1) } { continue }
        let (outfit, look) = (&asked.outfits[i], match look(i) { Ok(l) => l, Err(e) => { failed.lock().unwrap().get_or_insert(format!("{}: {e}", asked.outfits[i].id)); break } });
        let line = |pose: Option<&String>, motion: Option<&String>, frame, times, found| Line { id: outfit.id.clone(), pose: pose.cloned(), motion: motion.cloned(), frame, times, found };
        let (mut out, mut seen) = (vec![], [0; 3]);
        if k == 0 {
            for (name, p) in &outfit.poses {
                match kit.rig.posed(p) { Ok(s) => out.extend(look.outline(&s).into_iter().map(|f| line(Some(name), None, None, 1, f))), Err(e) => { failed.lock().unwrap().get_or_insert(format!("{} {name}: {e}", outfit.id)); } }
                seen[0] += 1;
            }
        } else {
            let fitted = |n: usize| kit.rig.motions[names[n]].fitted(&look.worn.outfit.hold);
            let frames = &picked[i].get_or_init(|| { let mut poses = HashSet::new(); (0..names.len()).map(|n| (0..if asks(n) { fitted(n).frames + 1 } else { 0 }).filter(|&f| poses.insert(pose_of(&kit.rig.state(fitted(n), f as f64)))).collect()).collect() })[k - 1];
            let (name, m) = (names[k - 1], fitted(k - 1));
            let mut worst: BTreeMap<(&str, Option<&str>), (usize, usize, Found)> = BTreeMap::new();
            let mut before: Option<(String, Arc<Picture>)> = None;
            for f in 0..=m.frames {
                let (s, mut found) = (kit.rig.state(m, f as f64), vec![]);
                let same = format!("{s:?}");
                if before.as_ref().is_none_or(|b| b.0 != same) {
                    let now = Arc::new(look.picture(&s));
                    if let Some((_, was)) = &before { look.jumps(m, f as f64 - 1.0, was, &now, &mut found) }
                    before = Some((same, now));
                }
                if frames.binary_search(&f).is_ok() { found.extend(look.outline(&s)); seen[2] += 1 }
                for one in found.into_iter().filter(|f| !f.passing) {
                    let w = worst.entry((one.kind, one.kept)).or_insert_with(|| (0, f, one.clone()));
                    w.0 += 1;
                    if weight(&one) > weight(&w.2) { (w.1, w.2) = (f, one) }
                }
                seen[1] += 1;
            }
            out.extend(worst.into_values().map(|(times, f, found)| line(None, Some(name), Some(f), times, found)));
        }
        let mut to = told.lock().unwrap();
        to.0.extend(out);
        for (a, b) in to.1.iter_mut().zip(seen) { *a += b }
    }); });
    if let Some(e) = failed.into_inner().unwrap() { return Err(bad(&e)) }
    let (mut found, [poses, frames, outlines]) = told.into_inner().unwrap();
    found.sort_by(|a: &Line, b: &Line| (&a.id, &a.motion, &a.pose, a.frame, a.found.kind).cmp(&(&b.id, &b.motion, &b.pose, b.frame, b.found.kind)));
    Ok(Told { outfits: asked.outfits.len(), poses, frames, outlines, found })
}

#[cfg(test)]
mod test {
    use super::*;

    fn found(alone: Area, over: &Area) -> Vec<(&'static str, P)> {
        let visible = put(&alone, over, OverlayRule::Difference);
        outline(&Shown { visible, pieces: vec![], alone }).into_iter().map(|f| (f.kind, f.at)).collect()
    }
    fn ring(n: usize, mid: P, r: f64) -> Vec<P> { (0..n).map(|i| { let a = i as f64 / n as f64 * std::f64::consts::TAU; [mid[0] + r * a.cos(), mid[1] + r * a.sin()] }).collect() }
    fn back(mut r: Vec<P>) -> Vec<P> { r.reverse(); r }

    #[test]
    fn what_a_pen_would_not_draw_is_found_in_an_edge() {
        let box_of = |x: f64, y: f64, w: f64, h: f64| vec![[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
        let none = Area::new();
        assert_eq!(found(vec![ring(400, [100.0, 100.0], 20.0)], &none), []);
        assert_eq!(found(vec![box_of(80.0, 80.0, 30.0, 30.0)], &none), []);
        // a side bent by 6 degrees half way
        assert_eq!(found(vec![vec![[80.0, 80.0], [95.0, 80.8], [110.0, 80.0], [110.0, 110.0], [80.0, 110.0]]], &none).iter().map(|f| f.0).collect::<Vec<_>>(), ["꺾임"]);
        // the same bend where something drawn over it makes the edge
        let whole = vec![box_of(80.0, 70.0, 30.0, 40.0)];
        assert_eq!(found(whole.clone(), &vec![vec![[79.0, 69.0], [111.0, 69.0], [111.0, 80.0], [95.0, 80.8], [79.0, 80.0]]]), []);
        // a curve drawn as a polygon
        assert!(found(vec![ring(24, [100.0, 100.0], 9.0)], &none).iter().any(|f| f.0 == "각진 곡선"));
        // a hole, and a piece of its own
        let holed = vec![box_of(80.0, 80.0, 30.0, 30.0), back(ring(40, [95.0, 95.0], 0.5)), ring(40, [130.0, 95.0], 0.5)];
        assert_eq!(found(holed.clone(), &none).iter().map(|f| f.0).collect::<Vec<_>>(), ["틈", "조각"]);
        // ... the hole in one leg, and the same between an arm and the body: no fault in a motion
        let passing = |right: &str| {
            let half = |x: f64, bone: &str| Piece { skin: false, bone: Some(bone.into()), around: [x, 80.0, x + 15.0, 110.0], area: vec![box_of(x, 80.0, 15.0, 30.0)] };
            outline(&Shown { visible: holed.clone(), alone: holed.clone(), pieces: vec![half(80.0, "thighL"), half(95.0, right)] }).iter().find(|f| f.kind == "틈").unwrap().passing
        };
        assert_eq!([passing("calfL"), passing("foreL"), passing("thighR")], [false, true, true]);
    }

    /// The neck within a neckline, by a bare shoulder (setup051, every motion): one skin, no hole. Nothing behind it, or cloth all round it, is one.
    #[test]
    fn skin_going_on_into_skin_is_no_hole_in_the_outfit() {
        let box_of = |x: f64, w: f64| vec![[x, 80.0], [x + w, 80.0], [x + w, 110.0], [x, 110.0]];
        let holed = vec![box_of(80.0, 30.0), back(ring(40, [95.0, 95.0], 0.5))];
        let holes = |neck: bool, bare: bool| {
            let piece = |skin: bool, bone: Option<&str>, area: Area| Piece { skin, bone: bone.map(Arc::from), around: bounds(area.iter().flatten().copied()), area };
            let arm = vec![vec![[95.0, 80.0], [110.0, 80.0], [110.0, 110.0], [95.0, 110.0], [95.0, 95.5], [95.5, 95.0], [95.0, 94.5]]];
            let mut pieces = vec![piece(false, Some("torso"), holed.clone()), piece(bare, Some("upperR"), arm)];
            if neck { pieces.insert(0, piece(true, None, vec![box_of(90.0, 10.0)])) }
            outline(&Shown { visible: holed.clone(), alone: holed.clone(), pieces }).iter().filter(|f| f.kind == "틈").count()
        };
        assert_eq!([holes(true, true), holes(true, false), holes(false, true)], [0, 1, 1]);
    }

    /// The vest is as it was drawn (setup054): its colour had filled the shirt's side by the shoulder, a grey strip on each side with a slit by it.
    #[test]
    fn no_strip_of_the_vest_stands_beside_it() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let file = |f: &str| -> serde_json::Value { serde_json::from_slice(&std::fs::read(dir.join(f)).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap() };
        let item = file("items/setup054.json");
        let vest = item["parts"]["top"]["pieces"].as_array().unwrap().iter().find(|p| p["fill"] == "#4A4A4A" && p["bone"] == "torso").unwrap();
        let b = bounds(svg::points(&svg::path(vest["d"].as_str().unwrap()).unwrap()));
        assert!(b[0] > 89.0 && b[2] < 111.0, "{b:?}");
        let asked = serde_json::json!({ "kit": file("kit.json"), "head": "<g></g>", "outfits": [{ "id": "setup054", "items": [item] }] }).to_string();
        let told = run(asked.as_bytes(), 4, &["sway".into()]).unwrap();
        assert!(told.outlines > 20 && told.found.iter().all(|l| l.found.kind != "틈"), "{:?}", told.found);
    }

    /// The legs are drawn another way as one goes up, at one instant: left as it is where narrow (setup048) or looked at (setup044, setup006), told where wide (setup006 by another name).
    #[test]
    fn a_change_at_one_instant_is_a_jump_and_a_fast_one_is_not() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let file = |f: &str| -> serde_json::Value { serde_json::from_slice(&std::fs::read(dir.join(f)).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap() };
        let outfits: Vec<_> = [("new", "setup006"), ("setup006", "setup006"), ("setup044", "setup044"), ("setup048", "setup048")].iter().map(|(id, of)| serde_json::json!({ "id": id, "items": [file(&format!("items/{of}.json"))] })).collect();
        let asked = serde_json::json!({ "kit": file("kit.json"), "head": "<g></g>", "outfits": outfits }).to_string();
        let told = run(asked.as_bytes(), 4, &["stomp".into(), "wave".into()]).unwrap();
        let jumps: Vec<_> = told.found.iter().filter(|l| l.found.kind == "튐").collect();
        assert!(told.outlines > 20 && told.frames > 60, "{} {}", told.outlines, told.frames);
        assert!(jumps.iter().all(|l| l.motion.as_deref() == Some("stomp")), "{jumps:?}");
        assert_eq!(jumps.iter().map(|l| (&l.id[..], l.found.kept.is_some())).collect::<Vec<_>>(), [("new", false), ("setup006", true), ("setup044", true), ("setup048", true)]);
    }
}
