//! The studio's checks of what shows beside the clothes (feature "check"): the figure in parts (끊김), a line over a bare arm
//! (맨살 선), the body's skin past a top (피부 비침), a slit in a bare leg (맨다리 틈), and a line within a top that only its
//! bending kinks (안쪽 꺾임). As tools/pose_rig_lab/outline_check.py `apart`, `arm_breaks`, `skin_show`, `leg_slits` and
//! `inner_kinks` read them off pictures; here the figure is set out in K squares a unit, 64 of them worked on at a time, and the
//! lines are read off the shapes.
use super::check::{self, bone_at, inside, points, put, runs, Edge, Found, Shown, CORNER};
use super::flat::{lines_by, Area, Leaf, Outline};
use super::*;
use i_overlay::core::overlay_rule::OverlayRule;
use std::collections::{BTreeMap, HashSet};

const K: f64 = 8.0; // SKIN_SCALE
const WIDE: usize = 1600;
const HIGH: usize = 2240;
const FINE: f64 = 0.03; // how far a curve may be off in the squares
const NEAR_SKIN: f32 = 40.5 / 255.0; // SKIN_NEAR
const APART_MIN: f64 = 1.0;
const SEAM_MAX: f64 = 0.8;
const SEAM_DIFF: f64 = 24.0 / 255.0;
const SEAM_SIDE: f64 = 1.0; // a bare arm is some 7 wide
const SKIN_TOL: f64 = 14.5 / 255.0;
const PIXEL: f64 = 0.125; // arm_breaks' (LINE_SCALE)
const CUT: f64 = 0.06; // ... and a cut thinner than half of it is not seen
const SKIN_OPEN: usize = 6; // squares
const SKIN_SHOW: f64 = 3.5; // (SKIN_SHOW_LEN 4.0, read with the soft pixels at both its ends)
const SKIN_NECK: [P; 4] = [[95.0, 128.0], [105.0, 128.0], [105.0, 158.0], [95.0, 158.0]];
const SLIT_ROUND: [usize; 5] = [4, 4, 3, 3, 0]; // LEG_SLIT_CLOSE: a disc's half width, row by row
const SLIT_LEN: f64 = 1.0;
const SLIT_SKIN: f64 = 0.8;
/// a slit is one leg's where its middle line is so near, and the other leg's so much farther: else it is where two things part
const LEG_NEAR: f64 = 6.0;
const LEG_APART: f64 = 2.5;
/// an arm lies over what is this near its middle line: the gap beside it, or the line round it, is as it should be
const ARM_NEAR: f64 = 7.0;
const SEAM_SKIN: f64 = 0.5; // (so much bare skin on both sides of a seam)
const INNER_HAIR: f64 = 0.05; // (INNER_HAIR opened: three pixels of 40 a unit, less an edge's soft one)
const INNER_NEAR: f64 = 0.5;
const INNER_MIN: f64 = 1.0;
const DRAWN_NEAR: f64 = 1.0;
const DRAWN_TURN: f64 = 0.3;
const PAST: f64 = 0.075; // HIDDEN_PX
/// the mark the body's own skin is known by in check.rs (`named`)
pub const BARE: &str = "live:bare";

// ---- squares, a bit each

#[derive(Clone)]
struct Bits { wide: usize, on: Vec<u64> }
impl Bits {
    fn rows(&self) -> usize { self.on.len() / self.wide }
    fn has(&self, x: usize, y: usize) -> bool { self.on[y * self.wide + x / 64] >> (x % 64) & 1 == 1 }
    fn with(&self, o: &Bits, f: impl Fn(u64, u64) -> u64) -> Bits { Bits { wide: self.wide, on: self.on.iter().zip(&o.on).map(|(a, b)| f(*a, *b)).collect() } }
    /// Wider by half[0] each way on its own row, by half[n] on the nth rows up and down.
    fn wider(&self, half: &[usize]) -> Bits {
        let (w, rows) = (self.wide, self.rows());
        let mut out = vec![0; self.on.len()];
        let mut last: Option<(usize, Vec<u64>)> = None;
        for (dy, &h) in half.iter().enumerate() {
            if last.as_ref().is_none_or(|l| l.0 != h) {
                let mut wide = self.on.clone();
                for (row, to) in self.on.chunks_exact(w).zip(wide.chunks_exact_mut(w)) {
                    if row.iter().all(|v| *v == 0) { continue }
                    for k in 1..=h { for i in 0..w {
                        to[i] |= row[i] << k | row[i] >> k;
                        if i > 0 { to[i] |= row[i - 1] >> (64 - k) }
                        if i + 1 < w { to[i] |= row[i + 1] << (64 - k) }
                    } }
                }
                last = Some((h, wide));
            }
            let from = &last.as_ref().expect("just made").1;
            let past = dy * w;
            for (a, b) in out[past..].iter_mut().zip(&from[..(rows - dy.min(rows)) * w]) { *a |= b }
            if dy > 0 { for (a, b) in out.iter_mut().zip(&from[past.min(from.len())..]) { *a |= b } }
        }
        Bits { wide: w, on: out }
    }
    fn not(&self) -> Bits { Bits { wide: self.wide, on: self.on.iter().map(|v| !v).collect() } }
    fn thinner(&self, half: &[usize]) -> Bits { self.not().wider(half).not() }
    /// Its parts, squares touching at a corner together: each its runs (row, from, to).
    fn parts(&self) -> Vec<Vec<(usize, usize, usize)>> {
        let (mut all, mut group, mut before): (Vec<(usize, usize, usize)>, Vec<usize>, std::ops::Range<usize>) = (vec![], vec![], 0..0);
        fn root(g: &mut [usize], mut i: usize) -> usize { while g[i] != i { g[i] = g[g[i]]; i = g[i] } i }
        for y in 0..self.rows() {
            let row = &self.on[y * self.wide..(y + 1) * self.wide];
            let start = all.len();
            let mut x = 0;
            while x < self.wide * 64 {
                let rest = row[x / 64] >> (x % 64);
                if rest == 0 { x = (x / 64 + 1) * 64; continue }
                let from = x + rest.trailing_zeros() as usize;
                x = from;
                while x < self.wide * 64 { let gone = !row[x / 64] >> (x % 64); let n = gone.trailing_zeros() as usize; if n < 64 - x % 64 { x += n; break } x = (x / 64 + 1) * 64 }
                let i = all.len();
                all.push((y, from, x)); group.push(i);
                for j in before.clone() { if all[j].1 <= x && all[j].2 >= from { let (a, b) = (root(&mut group, i), root(&mut group, j)); group[a.max(b)] = a.min(b) } }
            }
            before = start..all.len();
        }
        let mut out: BTreeMap<usize, Vec<(usize, usize, usize)>> = BTreeMap::new();
        for i in 0..all.len() { let r = root(&mut group, i); out.entry(r).or_default().push(all[i]) }
        out.into_values().collect()
    }
}

/// A leaf as rings, its colour and how much of it covers.
struct Drawn { rings: Area, evenodd: bool, around: [f64; 4], colour: [f64; 3], alpha: f64, skin: bool, bare: bool }
fn told(l: &Leaf) -> Option<Drawn> {
    let (rings, evenodd): (Area, bool) = match (&l.shape, l.line) {
        (Outline::Drawn(d, m, e), None) => (lines_by(d, m, FINE).into_iter().map(|r| r.0).filter(|r| r.len() > 2).collect(), *e),
        _ => (l.area(), false),
    };
    if rings.is_empty() { return None }
    let skin = flat::rgb("#F39F8C").expect("a colour"); // (the skin's own is told as none)
    let c = l.rgb().unwrap_or(skin);
    Some(Drawn { around: bounds(rings.iter().flatten().copied()), rings, evenodd, colour: c.map(f64::from), alpha: l.alpha,
        skin: (0..3).all(|i| (c[i] - skin[i]).abs() <= NEAR_SKIN), bare: l.what() == Some(BARE) })
}

/// Where the line from a to b is within a shape: crossings as how far along, sorted, and which way each turns.
fn crossed(d: &Drawn, a: P, b: P) -> Vec<(f64, i32)> {
    let (u, n) = ([b[0] - a[0], b[1] - a[1]], (b[0] - a[0]).powi(2) + (b[1] - a[1]).powi(2));
    let side = |p: P| (p[0] - a[0]) * u[1] - (p[1] - a[1]) * u[0];
    let mut out = vec![];
    for r in &d.rings {
        for (i, p) in r.iter().enumerate() {
            let q = r[(i + 1) % r.len()];
            let (s, t) = (side(*p), side(q));
            if (s <= 0.0) == (t <= 0.0) { continue }
            let at = mix(*p, q, s / (s - t));
            out.push((((at[0] - a[0]) * u[0] + (at[1] - a[1]) * u[1]) / n, if t > s { 1 } else { -1 }));
        }
    }
    out.sort_unstable_by(|x, y| x.0.total_cmp(&y.0));
    out
}

/// How much of a pixel's width about t a shape covers (its crossings from `crossed`).
fn covers(x: &[(f64, i32)], evenodd: bool, from: f64, to: f64) -> f64 {
    let (mut turns, mut sum) = (0, 0.0);
    for (k, c) in x.iter().enumerate() {
        turns += c.1;
        if if evenodd { k % 2 == 0 } else { turns != 0 } { sum += (x.get(k + 1).map_or(to, |n| n.0).min(to) - c.0.max(from)).max(0.0) }
    }
    sum / (to - from)
}

/// 끊김 (the backdrop through an arm) and 맨살 선, along an arm's middle line.
fn along(all: &[Drawn], line: &[P; 3]) -> (Vec<Found>, Vec<Found>) {
    struct Run { from: f64, to: f64, at: P, colour: Option<[f64; 3]> } // (none: nothing drawn there)
    // the line in runs of one colour; and the colour a pixel has where one thing ends or another begins (two pieces that meet
    // each cover a half of it, and what is under them comes through)
    let (mut runs, mut edges): (Vec<Run>, Vec<(f64, P, [f64; 3])>) = (vec![], vec![]);
    let mut gone = 0.0;
    for (a, b) in [(line[0], line[1]), (line[1], line[2])] {
        let long = hyp(a, b);
        if long < 1e-6 { continue }
        let on: Vec<(&Drawn, Vec<(f64, i32)>)> = all.iter().filter(|d| d.around[0] <= a[0].max(b[0]) && d.around[2] >= a[0].min(b[0]) && d.around[1] <= a[1].max(b[1]) && d.around[3] >= a[1].min(b[1]))
            .map(|d| (d, crossed(d, a, b))).filter(|x| !x.1.is_empty()).collect();
        let colour = |from: f64, to: f64| {
            let (mut c, mut cover) = ([0.0; 3], 0.0);
            for (d, x) in &on {
                let k = d.alpha * covers(x, d.evenodd, from, to);
                if k <= 0.0 { continue }
                cover += (1.0 - cover) * k;
                for h in 0..3 { c[h] += (d.colour[h] - c[h]) * k / cover }
            }
            (cover >= 0.5).then_some(c)
        };
        let mut cuts: Vec<f64> = on.iter().flat_map(|x| x.1.iter().map(|c| c.0)).filter(|t| (0.0..1.0).contains(t)).chain([0.0, 1.0]).collect();
        cuts.sort_unstable_by(f64::total_cmp);
        let half = PIXEL / 2.0 / long;
        for &t in cuts.iter().filter(|t| (half..1.0 - half).contains(*t)) { if let Some(c) = colour(t - half, t + half) { edges.push((gone + t * long, mix(a, b, t), c)) } }
        for w in cuts.windows(2).filter(|w| (w[1] - w[0]) * long > 1e-4) {
            let (c, to) = (colour(w[0], w[1]), gone + w[1] * long);
            match runs.last_mut() { Some(l) if l.colour == c => l.to = to, _ => runs.push(Run { from: gone + w[0] * long, to, at: mix(a, b, (w[0] + w[1]) / 2.0), colour: c }) }
        }
        gone += long;
    }
    let differ = |a: &[f64; 3], b: &[f64; 3]| (0..3).map(|k| (a[k] - b[k]).abs()).fold(0.0, f64::max);
    let skin = flat::rgb("#F39F8C").expect("a colour").map(f64::from);
    let cut = runs.iter().filter(|r| r.colour.is_none() && r.to - r.from > CUT).map(|r| Found { kind: "끊김", at: r.at, size: r.to - r.from, ..Found::default() }).collect();
    let mut seams = vec![];
    let bare: Vec<(&Run, [f64; 3])> = runs.iter().filter_map(|r| Some((r, r.colour.filter(|c| r.to - r.from >= SEAM_SKIN && differ(c, &skin) <= SKIN_TOL)?))).collect();
    let mut last = f64::MIN;
    for (at, p, c) in &edges {
        // (the skin before it and after it: the same run where the line is no wider than nothing)
        let (Some(a), Some(b)) = (bare.iter().rev().find(|r| r.0.from < at - 1e-6), bare.iter().find(|r| r.0.to > at + 1e-6)) else { continue };
        let far = (b.0.from - a.0.to).max(0.0);
        if far > SEAM_MAX || at - last < SEAM_MAX || differ(&a.1, &b.1) > SKIN_TOL || differ(c, &a.1) < SEAM_DIFF { continue }
        last = *at;
        seams.push(Found { kind: "맨살 선", at: *p, size: far, ..Found::default() });
    }
    (cut, seams)
}
/// ... A seam runs across the arm: it is there beside the middle line too, on both sides (a cloth's corner over the line is not).
fn arm(all: &[Drawn], line: &[P; 3], out: &mut Vec<Found>) {
    let (cut, seams) = along(all, line);
    out.extend(cut);
    if seams.is_empty() { return }
    let beside = [-SEAM_SIDE, SEAM_SIDE].map(|far| {
        let to = |a: P, b: P, p: P| { let k = far / hyp(a, b).max(1e-6); [p[0] - (b[1] - a[1]) * k, p[1] + (b[0] - a[0]) * k] };
        // (each of the arm's halves moved on its own)
        [[line[0], line[1]], [line[1], line[2]]].iter().flat_map(|[a, b]| { let (p, q) = (to(*a, *b, *a), to(*a, *b, *b)); along(all, &[p, mix(p, q, 0.5), q]).1 }).collect::<Vec<_>>()
    });
    out.extend(seams.into_iter().filter(|s| beside.iter().all(|b| b.iter().any(|f| hyp(f.at, s.at) < 2.0 * SEAM_SIDE))));
}

/// How far a point is from a line of three points.
fn off_line(l: &[P; 3], p: P) -> f64 { far_of(&[l[0], l[1]], p).min(far_of(&[l[1], l[2]], p)) }
/// What a pose is looked at with: each arm's middle line, each leg's where they are the outfit's to look at, the torso as it is turned.
pub struct Seen { pub arms: [[P; 3]; 2], pub legs: Option<[[P; 3]; 2]>, pub torso: M, /** the body's middle */ pub cx: f64, pub top: bool }

pub fn bare(leaves: &[Leaf], seen: &Seen) -> Vec<Found> { beside(&leaves.iter().filter_map(told).collect::<Vec<_>>(), seen) }
fn beside(all: &[Drawn], seen: &Seen) -> Vec<Found> {
    let mut out = vec![];
    for (i, line) in seen.arms.iter().enumerate() {
        let mut found = vec![];
        arm(all, line, &mut found);
        out.extend(found.into_iter().filter(|f| f.kind != "맨살 선" || off_line(&seen.arms[1 - i], f.at) > ARM_NEAR));
    }
    // the figure in squares: which leaf is the topmost there
    let b = all.iter().filter(|d| d.alpha >= 0.5).fold([f64::MAX, f64::MAX, f64::MIN, f64::MIN], |b, d| [b[0].min(d.around[0]), b[1].min(d.around[1]), b[2].max(d.around[2]), b[3].max(d.around[3])]);
    if b[0] > b[2] { return out }
    let px = |v: f64, most: usize| (v * K).clamp(0.0, most as f64) as usize;
    let [x0, y0, x1, y1] = [px(b[0] - 2.0, WIDE) / 64 * 64, px(b[1] - 2.0, HIGH), px(b[2] + 2.0, WIDE), px(b[3] + 2.0, HIGH)];
    let (wide, high) = ((x1 - x0).div_ceil(64), y1 - y0);
    let none = || Bits { wide, on: vec![0; wide * high] };
    let (mut figure, mut skin, mut own) = (none(), none(), none());
    let mut across = vec![];
    for d in all.iter().filter(|d| d.alpha >= 0.5) {
        runs(&d.rings, d.evenodd, [x0, y0, x1, y1], K, &mut across, |y, from, to| {
            let (row, mut x, to) = ((y - y0) * wide, from - x0, to - x0);
            while x < to {
                let (i, n) = (row + x / 64, (64 - x % 64).min(to - x));
                let m = (if n == 64 { u64::MAX } else { (1 << n) - 1 }) << (x % 64);
                figure.on[i] |= m;
                for (bits, on) in [(&mut skin, d.skin), (&mut own, d.bare)] { if on { bits.on[i] |= m } else { bits.on[i] &= !m } }
                x += n;
            }
        });
    }
    let lab = |x: f64, y: f64| [(x + x0 as f64) / K, (y + y0 as f64) / K];
    let size = |p: &[(usize, usize, usize)]| p.iter().map(|r| r.2 - r.1).sum::<usize>();
    let mid = |p: &[(usize, usize, usize)]| { let n = size(p) as f64; let s = p.iter().fold([0.0; 2], |s, r| { let w = (r.2 - r.1) as f64; [s[0] + w * (r.1 + r.2) as f64 / 2.0, s[1] + w * (r.0 as f64 + 0.5)] }); lab(s[0] / n, s[1] / n) };
    let long = |p: &[(usize, usize, usize)]| { let (a, b) = p.iter().fold((usize::MAX, 0), |m, r| (m.0.min(r.1), m.1.max(r.2))); ((b - a).max(p[p.len() - 1].0 - p[0].0 + 1)) as f64 / K };
    let parts = figure.parts();
    if let Some(most) = (0..parts.len()).max_by_key(|&i| size(&parts[i])) {
        for (i, p) in parts.iter().enumerate() {
            let area = size(p) as f64 / (K * K);
            if i != most && area >= APART_MIN { out.push(Found { kind: "끊김", at: mid(p), size: area, off: Some(0.0), ..Found::default() }) }
        }
    }
    if seen.top && own.on.iter().any(|v| *v != 0) {
        let square = [SKIN_OPEN; SKIN_OPEN + 1];
        let all_skin = own.with(&skin, |a, b| a | b);
        let open = all_skin.thinner(&square).wider(&square);
        let mut thin = own.with(&open, |a, b| a & !b);
        let neck = vec![SKIN_NECK.map(|q| ap(&seen.torso, q)).to_vec()];
        runs(&neck, false, [x0, y0, x1, y1], K, &mut across, |y, from, to| for x in from - x0..to - x0 { thin.on[(y - y0) * wide + x / 64] &= !(1 << (x % 64)) });
        // (a short top's belly: a band across the body's middle)
        let back = inv(&seen.torso);
        let belly = |p: &[(usize, usize, usize)]| { let (a, b) = p.iter().fold((f64::MAX, f64::MIN), |m, r| { let (x, y) = (ap(&back, lab(r.1 as f64, r.0 as f64))[0], ap(&back, lab(r.2 as f64, r.0 as f64))[0]); (m.0.min(x), m.1.max(y)) }); a < seen.cx && b > seen.cx };
        for p in thin.parts() { if long(&p) >= SKIN_SHOW && !belly(&p) { out.push(Found { kind: "피부 비침", at: mid(&p), size: long(&p), ..Found::default() }) } }
    }
    if let Some(legs) = &seen.legs {
        let gap = figure.wider(&SLIT_ROUND).thinner(&SLIT_ROUND).with(&figure, |a, b| a & !b);
        for p in gap.parts() {
            let at = mid(&p);
            let [l, r] = [off_line(&legs[0], at), off_line(&legs[1], at)];
            if long(&p) < SLIT_LEN || l.min(r) > LEG_NEAR || (l - r).abs() < LEG_APART || seen.arms.iter().any(|a| off_line(a, at) < ARM_NEAR) { continue }
            let (mut edge, mut of_skin) = (HashSet::new(), 0);
            for &(y, a, b) in &p { for y in y.saturating_sub(2)..(y + 3).min(high) { for x in a.saturating_sub(2)..(b + 2).min(wide * 64) { if figure.has(x, y) && edge.insert((x, y)) && skin.has(x, y) { of_skin += 1 } } } }
            if of_skin as f64 > SLIT_SKIN * edge.len().max(1) as f64 { out.push(Found { kind: "맨다리 틈", at, size: long(&p), ..Found::default() }) }
        }
    }
    out
}

// ---- a line within the top

/// The torso's pieces as their paints show, each paint's region (none over them: as if the arms were away).
fn paints(leaves: &[Leaf]) -> Vec<(String, Area)> {
    let mut out: Vec<(String, Area)> = vec![];
    for l in leaves.iter().filter(|l| l.what() == Some("torso") && l.alpha > 0.02) {
        let a = l.area();
        if a.is_empty() { continue }
        let key = format!("{} {:.2}", l.fill.to_ascii_lowercase(), l.alpha);
        for (k, r) in out.iter_mut() { if *k != key { *r = put(r, &a, OverlayRule::Difference) } }
        match out.iter_mut().find(|x| x.0 == key) { Some(x) => x.1 = put(&x.1, &a, OverlayRule::Union), None => out.push((key, a)) }
    }
    out
}
/// The torso at rest, in its own space, its sides cut short enough to be bent.
pub struct Rest(Vec<(String, Area)>);
impl Rest {
    pub fn of(leaves: &[Leaf], torso: &M) -> Rest {
        let back = inv(torso);
        let fine = |r: &Vec<P>| (0..r.len()).flat_map(|i| { let (a, b) = (r[i], r[(i + 1) % r.len()]); let n = (hyp(a, b) / 0.25).ceil().max(1.0) as usize; (0..n).map(move |k| mix(a, b, k as f64 / n as f64)) }).map(|p| ap(&back, p)).collect();
        Rest(paints(leaves).into_iter().map(|(k, a)| (k, a.iter().map(fine).collect())).collect())
    }
}
fn far(a: &Area, p: P) -> f64 { a.iter().flat_map(|r| (0..r.len()).map(move |i| [r[i], r[(i + 1) % r.len()]])).map(|s| far_of(&s, p)).fold(f64::MAX, f64::min) }
fn far_of(&[a, b]: &[P; 2], p: P) -> f64 {
    let (u, n) = ([b[0] - a[0], b[1] - a[1]], (b[0] - a[0]).powi(2) + (b[1] - a[1]).powi(2));
    let t = if n < 1e-12 { 0.0 } else { (((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]) / n).clamp(0.0, 1.0) };
    hyp(p, [a[0] + u[0] * t, a[1] + u[1] * t])
}
/// 안쪽 꺾임: where a line between two paints of the top kinks, with the top on both sides of it, and is not where the drawing
/// at rest, bent as the pose bends it (`go`), has it.
pub fn inner(leaves: &[Leaf], s: &Shown, rest: &Rest, go: &dyn Fn(P) -> P) -> Vec<Found> { kinks(&paints(leaves), s, rest, go) }
fn kinks(now: &[(String, Area)], s: &Shown, rest: &Rest, go: &dyn Fn(P) -> P) -> Vec<Found> {
    if now.len() < 2 { return vec![] }
    let mut out: Vec<Found> = vec![];
    for (key, area) in now {
        let mut ideal: Option<Area> = None;
        for r in area.iter().filter(|r| check::signed(r).abs() >= INNER_MIN) {
            let e = Edge::of(r);
            for p in points(&e, s).iter().filter(|p| p.turn < CORNER) {
                let at = e.at(p.i);
                let of_top = |q: P| inside(&s.visible, q) && bone_at(s, q).as_deref() == Some("torso");
                if ![PAST, -PAST].iter().all(|d| of_top(e.beside(p.i, *d))) || out.iter().any(|f| hyp(f.at, at) < INNER_NEAR) { continue }
                let Some((_, was)) = rest.0.iter().find(|x| x.0 == *key) else { continue };
                let ideal = ideal.get_or_insert_with(|| was.iter().map(|r| r.iter().map(|q| go(*q)).collect()).collect());
                let steps = (INNER_NEAR / check::STEP_ALONG) as isize;
                if (-steps..=steps).step_by(8).all(|d| far(ideal, e.at(p.i + d)) <= INNER_HAIR) { continue }
                // (moved a little, but the drawing's own corner)
                let drawn = ideal.iter().filter(|r| { let b = bounds(r.iter().copied()); (0..2).all(|k| at[k] > b[k] - DRAWN_NEAR && at[k] < b[k + 2] + DRAWN_NEAR) })
                    .any(|r| { let e = Edge::of(r); let much = |i| e.turn(i, check::SHORT).abs();
                        (0..e.n()).any(|i| { let d = hyp(e.at(i), at); d < DRAWN_NEAR && ((much(i) - p.turn).abs() < p.turn * DRAWN_TURN || d < INNER_HAIR && much(i) > p.turn) && much(i) >= much(i - 1) && much(i) >= much(i + 1) }) });
                if !drawn { out.push(Found { kind: "안쪽 꺾임", at, size: p.turn, off: Some(p.off), ..Found::default() }) }
            }
        }
    }
    out
}

#[cfg(test)]
mod test {
    use super::*;
    use super::check::Piece;

    const SKIN: [f64; 3] = [243.0 / 255.0, 159.0 / 255.0, 141.0 / 255.0];
    const DARK: [f64; 3] = [0.2; 3];
    fn piece(ring: &[P], colour: [f64; 3], bare: bool) -> Drawn { Drawn { rings: vec![ring.to_vec()], evenodd: false, around: bounds(ring.iter().copied()), colour, alpha: 1.0, skin: colour == SKIN, bare } }
    fn rect(x: f64, y: f64, w: f64, h: f64, colour: [f64; 3]) -> Drawn { piece(&[[x, y], [x + w, y], [x + w, y + h], [x, y + h]], colour, false) }
    const ARMS: [[P; 3]; 2] = [[[62.0, 103.0], [80.0, 103.0], [98.0, 103.0]], [[138.0, 103.0], [120.0, 103.0], [102.0, 103.0]]];
    fn kinds(all: &[Drawn]) -> Vec<&'static str> { with(all, ARMS) }
    fn with(all: &[Drawn], arms: [[P; 3]; 2]) -> Vec<&'static str> {
        let seen = Seen { arms, torso: ID, cx: 100.0, top: true, legs: Some([[[89.0, 180.0], [89.0, 205.0], [89.0, 230.0]], [[111.0, 180.0], [111.0, 205.0], [111.0, 230.0]]]) };
        beside(all, &seen).into_iter().map(|f| f.kind).collect()
    }
    /// a body with two arms held out and a leg (the other is not drawn)
    fn figure() -> Vec<Drawn> { vec![rect(60.0, 99.5, 80.0, 7.0, SKIN), rect(85.0, 90.0, 30.0, 100.0, DARK), rect(60.0, 99.5, 38.0, 7.0, SKIN), rect(102.0, 99.5, 38.0, 7.0, SKIN), rect(85.0, 190.0, 8.0, 40.0, SKIN)] }
    fn and(more: Vec<Drawn>) -> Vec<Drawn> { figure().into_iter().chain(more).collect() }

    #[test]
    fn what_shows_beside_the_clothes_is_found_and_the_clothes_own_corners_are_not() {
        assert_eq!(kinds(&figure()), [""; 0]);
        // a line across the bare arm; a sleeve's end over its middle alone; a sleeve
        assert_eq!(kinds(&and(vec![rect(72.0, 99.5, 0.2, 7.0, DARK)])), ["맨살 선"]);
        assert_eq!(kinds(&and(vec![piece(&[[70.0, 90.0], [76.0, 90.0], [73.1, 103.2], [72.9, 103.2]], DARK, false)])), [""; 0]);
        assert_eq!(kinds(&and(vec![rect(80.0, 98.0, 20.0, 10.0, DARK)])), [""; 0]);
        // the arm in two pieces that only touch, something dark under them
        let mut two = figure();
        two.insert(0, rect(70.0, 99.5, 4.0, 7.0, DARK));
        two[1] = rect(98.0, 99.5, 4.0, 7.0, SKIN);
        two[3] = rect(60.0, 99.5, 12.0, 7.0, SKIN);
        two.push(rect(72.0, 99.5, 26.0, 7.0, SKIN));
        assert_eq!(kinds(&two), ["맨살 선"]);
        // the arm cut off
        let mut cut = figure();
        cut[0] = rect(98.0, 99.5, 4.0, 7.0, SKIN);
        cut[2] = rect(60.0, 99.5, 10.0, 7.0, SKIN);
        cut.push(rect(71.0, 99.5, 27.0, 7.0, SKIN));
        assert_eq!(kinds(&cut), ["끊김", "끊김"]); // (its middle, and the piece)
        // the body's skin past the cloth, thin and wide
        let skin = |w: f64| { let mut all = figure(); all.insert(0, piece(&[[115.0 - 1.0, 120.0], [115.0 + w, 120.0], [115.0 + w, 130.0], [115.0 - 1.0, 130.0]], SKIN, true)); all };
        assert_eq!(kinds(&skin(0.5)), ["피부 비침"]);
        assert_eq!(kinds(&skin(5.0)), [""; 0]);
        // ... a thin band of it under a short top is its belly; one that stops at the middle is not
        let band = |w: f64| { let mut all = figure(); all[1] = rect(85.0, 90.0, 30.0, 80.0, DARK); all.insert(0, piece(&[[85.0, 169.0], [85.0 + w, 169.0], [85.0 + w, 171.0], [85.0, 171.0]], SKIN, true)); all.push(rect(85.0, 170.5, 30.0, 19.5, DARK)); all };
        assert_eq!([kinds(&band(30.0)), kinds(&band(10.0))], [vec![], vec!["피부 비침"]]);
        // a slit into the bare leg, and the legs' own parting
        let slit = |x: f64| { let mut all = figure(); all.pop(); all.push(piece(&[[x, 190.0], [x + 8.0, 190.0], [x + 8.0, 208.0], [x + 4.0, 210.0], [x + 8.0, 210.6], [x + 8.0, 230.0], [x, 230.0]], SKIN, false)); all };
        assert_eq!(kinds(&slit(85.0)), ["맨다리 틈"]);
        assert_eq!(kinds(&slit(95.5)), [""; 0]);
        // ... the same where a hand lies on it, and a line where the other arm crosses
        // (the arm is not drawn there, which is told as such)
        assert!(!with(&slit(85.0), [ARMS[0], [[138.0, 180.0], [115.0, 195.0], [90.0, 207.0]]]).contains(&"맨다리 틈"));
        assert!(!with(&and(vec![rect(72.0, 99.5, 0.2, 7.0, DARK)]), [ARMS[0], [[138.0, 103.0], [100.0, 130.0], [72.0, 105.0]]]).contains(&"맨살 선"));
    }

    #[test]
    fn a_line_within_the_top_is_told_where_the_bend_kinks_it_and_not_where_it_is_drawn_so() {
        let cloth = |dip: f64| { // two paints, the line between them at 110, off it by `dip` in its middle
            let line = [[85.0, 110.0], [100.0, 110.0 + dip], [115.0, 110.0]];
            vec![("a 1.00".to_string(), vec![vec![[85.0, 90.0], [115.0, 90.0], line[2], line[1], line[0]]]), ("b 1.00".to_string(), vec![vec![line[0], line[1], line[2], [115.0, 130.0], [85.0, 130.0]]])]
        };
        let whole: Area = vec![vec![[85.0, 90.0], [115.0, 90.0], [115.0, 130.0], [85.0, 130.0]]];
        let s = Shown { visible: whole.clone(), alone: whole.clone(), pieces: vec![Piece { skin: false, bone: Some("torso".into()), around: [85.0, 90.0, 115.0, 130.0], area: whole }] };
        let told = |now: f64, rest: f64| kinks(&cloth(now), &s, &Rest(cloth(rest)), &|q| q).len();
        assert_eq!([told(0.0, 0.0), told(1.5, 0.0), told(1.5, 1.5), told(1.6, 1.5), told(1.5, 4.0)], [0, 1, 0, 0, 1]);
    }
}
