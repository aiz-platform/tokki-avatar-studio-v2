//! A frame of an outfit, for the apps and the studio's page alike, as a tree (svg.rs). Its pieces have the names they had in
//! the page's rigSvg (git show 63c3eb20:tools/pose_rig_lab/page.html, with what was written by each).
use super::bend::*;
use super::flat::ITEM;
use super::item::*;
use super::rig::*;
use super::svg::*;
use super::{Kit, Legs, Outfit, Shoe};
use std::cell::OnceCell;
use std::collections::{HashMap, HashSet};
use std::sync::Arc;

const SIDE_LINE: P = [44.0, 56.0];
const ELBOW_SEAM: f64 = 0.1;
const ELBOW_INSIDE: f64 = 0.05;
const ELBOW_ROUND: f64 = 2.0;
const ELBOW_ROUND_DEG: f64 = 3.0;
const ELBOW_TOOTH: f64 = 12.0;
const ELBOW_CROOK: f64 = 2.0;
const SLEEVE_OVER: f64 = 0.3;
const OWN_LINE_BEND: P = [130.0, 150.0];
const ARM_HALF: f64 = 7.5;
const SKIN_IN: f64 = 0.4;
const THIGH_TOP: f64 = 189.6;
const THIGH_UP: f64 = 6.0;
const SKIN_SIDE: [f64; 3] = [157.0, 176.0, 5.0];
const SKIN_THIN: f64 = 0.8;
const SKIN_UNDER_CLOTH: f64 = 1.5;
const BEHIND_LINE: f64 = 0.35;
const CREASE_ON: f64 = 8.0;
const BEHIND_FADE: f64 = 4.0;
const SIT_WAIST: f64 = 3.0;
const HEM_HIP_TURN: P = [0.17, 0.34];
const PAST_EDGE: f64 = 0.4;
const KNEE_CAP: f64 = 0.7;
const SKIN_KNEE: f64 = 8.0;
const SKIN_LESS: f64 = 2.0;
const HEM_CLIP_PAD: f64 = 8.0;
const HEM_CLIP_DOWN: f64 = 80.0;
const TUCK_EDGE: f64 = 0.6;
const TUCK_ROUND: f64 = 6.0;
const FOLD_PAST: f64 = 9.0;
const FOLD_BEND: P = [90.0, 115.0];
const SEAM_ARM: f64 = 50.0;
const BAND_ARM: P = [16.0, 27.0];
const HEM_DOWN: f64 = 2.0;
const HEM_ARM: P = [20.0, 80.0];
const SOCK_OVER: f64 = 0.8;
const SOCK_UNDER: f64 = 1.5;
const SOCK_SKIN: f64 = 4.0;
const SOCK_IN: f64 = 229.0;
const TROUSERS_HEM: f64 = 227.0;
const HEM_LOW: f64 = 4.9;
const HAND_R: f64 = 10.0;
const HAND_LOW: f64 = 194.0;
const HEM_CORNER: f64 = 0.8;
const SAMPLE_SHOE_TOP: f64 = 226.5;
const SHOE_LEAN: f64 = 0.8;
const LONG_HEM: f64 = 226.0;
const ANKLE: P = [89.2, 110.692]; // a foot turned to the side: the ankles' middles, from there back to its heel,
const HEEL: f64 = 6.35;
const HEEL_IN: f64 = 0.4; // how far in from the hem's back that stands, a boot up over the ankle
const BOOT_TOP: f64 = 223.0;
const TOE_UP: f64 = 2.8; // px: how far a turned toe comes up over a skirt's hem beside it, and how far out from it
const TOE_OUT: f64 = 1.5;
const TOE_SHORT: f64 = 0.4; // times as long as it is, a side's toe at the middle of the turn
const KNEE_FOLDED: f64 = 130.0;
const TAIL: [f64; 3] = [6.0, 2.0, 60.0]; // sway, lean, every

fn ramp(v: f64, [a, b]: P) -> f64 { ((v - a) / (b - a)).clamp(0.0, 1.0) }
fn sub(a: P, b: P) -> P { [a[0] - b[0], a[1] - b[1]] }
fn dot(a: P, b: P) -> f64 { a[0] * b[0] + a[1] * b[1] }
fn cross(a: P, b: P) -> f64 { a[0] * b[1] - a[1] * b[0] }
fn unit(a: P) -> P { let l = match a[0].hypot(a[1]) { 0.0 => 1.0, l => l }; [a[0] / l, a[1] / l] }
fn on(p: P, d: P, t: f64) -> P { [p[0] + d[0] * t, p[1] + d[1] * t] }
fn deg(m: &M) -> f64 { m[1].atan2(m[0]).to_degrees() }
fn black(line: f64, alpha: f64) -> Paint { Paint { fill: Some("none".into()), stroke: Some("#000".into()), width: Some(line), stroke_opacity: Some(alpha), ..Paint::default() } }
fn drawn(d: Vec<Seg>, paint: Paint) -> Node { Node::Path(Path::new(Arc::new(d), paint)) }
/// all under a height, in a space (`h`: M-1000 h H1000 V1000 H-1000 Z)
fn below(m: M, h: f64) -> Arc<Clip> { Arc::new(Clip { shapes: vec![(poly(&[[-1000.0, h], [1000.0, h], [1000.0, 1000.0], [-1000.0, 1000.0]]), m, false)], ..Clip::default() }) }
fn without(rings: &[Vec<P>], nodes: Nodes) -> Nodes { if rings.is_empty() || nodes.is_empty() { nodes } else { vec![clipped(Clip::without(rings), nodes)] } }
fn clip_of(shapes: Vec<(D, M, bool)>) -> Arc<Clip> { Arc::new(Clip { shapes, ..Clip::default() }) }
fn own_paths(nodes: &[Node]) -> Nodes { nodes.iter().filter(|n| matches!(n, Node::Path(_))).cloned().collect() }
fn faded(opacity: f64, kids: Nodes) -> Node { group(Group { opacity, kids, ..Group::default() }) }

/// elbowFillet: what is added where two halves of a limb meet, and what is cut of them (in the world)
#[derive(Default)]
pub(super) struct Fillet { pub(super) fill: Vec<D>, pub(super) trim: Vec<Seg> }
pub(super) fn fillet(rig: &Rig, w: &Worlds, edges: Option<&Elbow>) -> Fillet {
    let Some(edges) = edges else { return Fillet::default() };
    let (u_, f_) = (&w[edges.up], &w[edges.down]);
    let (mut d, mut trim): (Vec<D>, Vec<Seg>) = (vec![], vec![]);
    let bend = |u: P, f: P| dot(u, f).clamp(-1.0, 1.0).acos();
    for (i, e) in edges.lines.iter().enumerate() {
        let (u0, f0) = (ap(u_, e.u0), ap(f_, e.f0));
        let (u, f) = (unit(sub(ap(u_, e.u1), u0)), unit(sub(ap(f_, e.f1), f0)));
        let other = &edges.lines[1 - i];
        let c = ap(u_, other.u0);
        let out = unit(sub(u0, on(c, u, dot(sub(u0, c), u))));
        if dot(f, out) > 1e-3 {
            if dot(u, f) >= 0.0 || dot(u, f) < -(std::f64::consts::PI / 6.0).cos() { continue }
            let den = cross(u, f);
            if den.abs() < 1e-6 { continue }
            let x = on(u0, u, cross(sub(f0, u0), f) / den);
            let (tu, tf) = (on(x, u, ELBOW_CROOK), on(x, f, ELBOW_CROOK));
            let r = ELBOW_CROOK * (bend(u, f) / 2.0).tan();
            let mut p = vec![Seg::M(x), Seg::L(tu)];
            arc(tu, r, r, 0.0, false, cross(sub(tu, x), sub(tf, x)) <= 0.0, tf, &mut p);
            p.push(Seg::Z);
            d.push(Arc::new(p));
            continue;
        }
        if dot(f, out) > -1e-3 { continue }
        let den = cross(f, u);
        if den.abs() < 1e-6 { continue }
        let g = sub(u0, f0);
        let (a, b) = (cross(f, g) / den, cross(u, g) / den);
        let wide = bend(u, f) <= std::f64::consts::PI * (1.0 - ELBOW_ROUND_DEG / 180.0);
        let (mu, mf) = (mix(u0, c, 0.5), mix(f0, ap(f_, other.f0), 0.5));
        if !(a > 0.0 && b > 0.0) && !(wide && a.abs().max(b.abs()) <= ELBOW_ROUND) { d.push(poly(&[mu, u0, f0, mf])); continue }
        let x = on(u0, u, -a);
        let len = if wide { ELBOW_ROUND.max(a.min(b)) } else { a.min(b) };
        let (tu, tf) = (on(x, u, len), on(x, f, len));
        let r = len * (bend(u, f) / 2.0).tan();
        let sweep = cross(sub(tu, x), sub(tf, x)) <= 0.0;
        let mut p = vec![Seg::M(mu)];
        if a >= len { p.push(Seg::L(u0)) }
        p.push(Seg::L(tu));
        arc(tu, r, r, 0.0, false, sweep, tf, &mut p);
        if b >= len { p.push(Seg::L(f0)) }
        p.extend([Seg::L(mf), Seg::Z]);
        d.push(Arc::new(p));
        if len > a.min(b) {
            let (nu, nf) = ([-u[1], u[0]], [f[1], -f[0]]);
            let s = if dot(nu, out) > 0.0 { len } else { -len };
            trim.extend([Seg::M(tu), Seg::L(on(tu, nu, s)), Seg::L(on(x, unit([nu[0] + nf[0], nu[1] + nf[1]]), s)), Seg::L(on(tf, nf, s)), Seg::L(tf)]);
            arc(tf, r, r, 0.0, false, !sweep, tu, &mut trim);
            trim.push(Seg::Z);
        }
    }
    let mut cut_ends: [[Option<P>; 2]; 2] = [[None; 2]; 2]; // [upper, fore][line]
    if !edges.knee && edges.lines.len() == 2 {
        let ends: Vec<[P; 4]> = edges.lines.iter().map(|e| { let (u0, f0) = (ap(u_, e.u0), ap(f_, e.f0)); [u0, f0, unit(sub(ap(u_, e.u1), u0)), unit(sub(ap(f_, e.f1), f0))] }).collect();
        for i in 0..2 {
            let ([mu0, mf0, mu, mf], [ou0, of0, ou, of]) = (ends[i], ends[1 - i]);
            let away = |p: P, d: P, q: P| { let n = [-d[1], d[0]]; if dot(sub(p, q), n) > 0.0 { n } else { [-n[0], -n[1]] } };
            if dot(ou, of) <= 0.0 || dot(of, away(ou0, ou, mu0)) >= 0.0 { continue }
            for (k, p0, p1, dir, q, d, from) in [(1, mf0, of0, mf, ou0, ou, mu0), (0, mu0, ou0, mu, of0, of, mf0)] {
                let n = away(q, d, from);
                let (far, cut) = (dot(sub(p0, q), n), unit(sub(p1, p0)));
                let (s, t) = (-far / dot(cut, n), -far / dot(dir, n));
                if !(far > ELBOW_INSIDE && s > 0.0 && t > 0.0 && t < ELBOW_TOOTH) { continue }
                let (a, b) = (on(p0, cut, s), on(p0, dir, t));
                let a0 = on(a, dir, -2.0 * ELBOW_SEAM);
                cut_ends[k][i] = Some(a);
                trim.extend(poly(&[a0, b, on(b, n, far + 1.0), on(a0, n, far + 1.0)]).iter());
            }
        }
    }
    let c = ap(f_, rig.pivots[edges.down]);
    let off = |a: P, b: P| cross(unit(sub(b, a)), sub(c, a)).abs() - ELBOW_INSIDE;
    let r = edges.lines.iter().flat_map(|e| [off(ap(u_, e.u0), ap(u_, e.u1)), off(ap(f_, e.f0), ap(f_, e.f1))]).fold(edges.skin + SLEEVE_OVER / 2.0, f64::min);
    if edges.lines.len() == 2 {
        for (k, m) in [u_, f_].into_iter().enumerate() {
            let [p, q] = [0, 1].map(|i| cut_ends[k][i].unwrap_or_else(|| ap(m, if k == 0 { edges.lines[i].u0 } else { edges.lines[i].f0 })));
            let t = unit(sub(q, p));
            let (v, a, b) = ([-t[1] * ELBOW_SEAM, t[0] * ELBOW_SEAM], on(p, t, ELBOW_INSIDE), on(q, t, -ELBOW_INSIDE));
            d.push(poly(&[sub(a, v), sub(b, v), on(b, v, 1.0), on(a, v, 1.0)]));
        }
    }
    d.push(Arc::new(ellipse(c[0], c[1], r, r)));
    Fillet { fill: d, trim }
}

struct Fold { e: P, n: P, t: P, mine: P, bend: f64 }
fn fold_of(w: &Worlds, el: &Elbow, b: usize) -> Fold {
    let line = |m: &M, f: fn(&Line) -> (P, P)| [0, 1].map(|i| { let (a, z) = f(&el.lines[i]); [ap(m, a), ap(m, z)] });
    let (u, f) = (line(&w[el.up], |l| (l.u0, l.u1)), line(&w[el.down], |l| (l.f0, l.f1)));
    let away = |l: &[[P; 2]; 2]| unit(std::array::from_fn(|k| l[0][1][k] - l[0][0][k] + l[1][1][k] - l[1][0][k]));
    let (mine, other) = if is_upper(b) { (away(&u), away(&f)) } else { (away(&f), away(&u)) };
    let n = unit(sub(other, mine));
    Fold { e: mix(u[0][0], u[1][0], 0.5), n, t: [-n[1], n[0]], mine, bend: (-dot(mine, other)).clamp(-1.0, 1.0).acos().to_degrees() }
}

/// inCloth: a point in what is drawn (its own pieces, not the other half's under them)
fn in_cloth(nodes: &[Node], p: P) -> bool {
    nodes.iter().any(|n| match n {
        Node::Group(g) => !g.turned && in_cloth(&g.kids, p),
        Node::Path(path) => {
            let [x, y] = ap(&inv(&path.m), p);
            let mut odd = false;
            for v in rings(&path.d) {
                let mut j = v.len().saturating_sub(1);
                for i in 0..v.len() {
                    if (v[i][1] > y) != (v[j][1] > y) && x < (v[j][0] - v[i][0]) * (y - v[i][1]) / (v[j][1] - v[i][1]) + v[i][0] { odd = !odd }
                    j = i;
                }
            }
            odd
        }
        Node::Ring { .. } => false,
    })
}

/// The sleeves as this pose has them: capsTurned and bandLaid.
struct Sleeves { bone: [Nodes; 11], met: [Option<Nodes>; 11], cap: [Nodes; 11], skin_from: Sides<f64> }
impl Sleeves {
    fn of(k: &Kit, v: &Placed, w: &Worlds) -> Sleeves {
        let mut s = Sleeves { bone: v.bone.clone(), met: Default::default(), cap: Default::default(), skin_from: v.skin_from };
        for b in 3..7 {
            let (side, own) = (side_of(b), own_paths(&v.bone[b]));
            let o = own_paths(&v.bone[if is_upper(b) { fore(side) } else { upper(side) }]);
            if own.len() == v.bone[b].len() || o.is_empty() || v.whole[side] { continue }
            let m = mul(&inv(&w[b]), &w[if is_upper(b) { fore(side) } else { upper(side) }]);
            let kids = o.iter().filter_map(|n| match n { Node::Path(p) if !p.tag.seam => Some(Node::Path(p.put(&m))), _ => None }).collect();
            s.cap[b] = vec![group(Group { clip: Some(ClipRef::Named(Name::Cap(b))), turned: true, kids, ..Group::default() })];
            s.bone[b] = own.iter().chain(&s.cap[b]).cloned().collect();
            s.met[b] = Some(own);
        }
        if let [Some(l), Some(r)] = v.band {
            for (side, mine) in [l, r].iter().enumerate() {
                let b = upper(side);
                let (arm, torso) = (mul(&w[b], mine), mul(&w[TORSO], &inv(&k.rig.rest_w[TORSO])));
                let e = ease(ramp(deg(&mul(&inv(&torso), &arm)).abs(), BAND_ARM));
                let m = mul(&inv(&w[b]), &std::array::from_fn(|k| torso[k] * (1.0 - e) + arm[k] * e));
                s.bone[b] = std::mem::take(&mut s.bone[b]).into_iter().map(|n| match n {
                    Node::Path(p) if p.tag.band => { let p = Node::Path(Path { m, ..p }); if matches!(&p, Node::Path(q) if q.paint.fill_opacity.is_some()) { named(Name::Band(b), vec![p]) } else { p } }
                    n => n,
                }).collect();
                if e < 1.0 { s.skin_from[side] = Some(k.arms[side].shoulder) }
            }
        }
        s
    }
}

type Done = (&'static str, usize);
/// A frame's drawing: under the engine's back hair, under the rest it draws of its own, and over them.
pub struct Drawn { pub runs: [Nodes; 3], pub names: HashMap<Name, Arc<Clip>>, /** how the top's body bends (none: it does not), for the outline check */ pub bend: Option<TorsoMove> }

struct Draw<'a> {
    k: &'a Kit, o: &'a Outfit, /** the shoe (or the sock alone) worn, as its feet are turned */ shoe: Option<&'a Shoe>, w: Worlds, st: State,
    top: Option<(&'a Top, Sleeves)>,
    mv: Option<TorsoMove>,
    bottom: OnceCell<PelvisMove<'a>>,
    skin: OnceCell<PelvisMove<'a>>,
    body: OnceCell<Arc<Nodes>>,
    names: HashMap<Name, Arc<Clip>>,
    done: HashSet<Done>, in_front: bool, behind: bool,
    last_pants: Option<usize>,
}

/// inBowl: an item going round by itself stays where it is, and the head in it goes up and down less the further it goes
const BOWL: [f64; 2] = [6.0, 9.0];
fn in_bowl(k: &Kit, head: &M) -> M {
    let at = |m: &M| ap(m, [100.0, k.rig.pivots[HEAD][1]])[1];
    let dy = at(head) - at(&k.rig.rest_w[HEAD]);
    let most = BOWL[usize::from(dy >= 0.0)];
    mul(&tr(0.0, most * (dy / most).tanh() - dy), head)
}

/// The body as the outfit lets it stand, and where its bones are.
pub fn placed(k: &Kit, o: &Outfit, posed: &State) -> (State, Worlds) {
    let st = k.rig.ruled(posed, &o.hold);
    let mut w = k.rig.worlds(&st);
    if o.special.as_ref().is_some_and(|s| s.round.is_some()) { w[HEAD] = in_bowl(k, &w[HEAD]) }
    (st, w)
}
pub fn draw(k: &Kit, o: &Outfit, posed: &State) -> (Drawn, Worlds) {
    let (st, w) = placed(k, o, posed);
    let turned = turned_feet(k, o, st.foot);
    let mut d = Draw { k, o, shoe: turned.as_ref().or(o.shoe.as_ref()), w, st, top: o.top.as_ref().map(|t| (t, Sleeves::of(k, &t.placed, &w))), mv: None, bottom: OnceCell::new(), skin: OnceCell::new(), body: OnceCell::new(),
                       names: HashMap::new(), done: HashSet::new(), in_front: false, behind: false, last_pants: None };
    d.mv = d.torso_moved();
    d.ordered();
    d.sleeve_clips();
    let mut runs: [Nodes; 3] = Default::default();
    let (mut run, order, mut head) = (0, d.st.order.clone(), false);
    let special = |d: &Draw| vec![group(Group { what: Some("special".into()), kids: d.special(), ..Group::default() })];
    for id in &order {
        let bone = k.rig.elements[*id].bone;
        if bone == Some(HEAD) { if !head { head = true; run = 2 } continue }
        if let Some(sp) = &o.special { if bone.is_some() { if d.done.insert(("special", 0)) { if !sp.over { runs[run].extend(special(&d)) } runs[run].push(item(ON_TORSO, true)) } continue } }
        if d.top.is_some() && bone.is_some() && d.done.insert(("bodySkin", 0)) { runs[run].extend(d.body_skin()) }
        let body_on = d.done.contains(&("torso", 0));
        let got = d.dressed(*id, &order);
        runs[run].extend(got);
        if bone.is_none() && run == 0 { runs[0].push(item(ON_TORSO, false)); run = 1 }
        if !body_on && d.done.contains(&("torso", 0)) && d.done.contains(&("skirt", 0)) { let t = o.owned("tuck", d.tucked()); runs[run].extend(t) }
        if d.top.is_some() { let c = d.creased(); runs[run].extend(c) }
    }
    if o.special.as_ref().is_some_and(|s| s.over) { runs[2].extend(special(&d)) }
    d.done.clear();
    d.in_front = true;
    let raised = d.st.raised.clone().filter(|f| f.1 > 0.001 && o.special.is_none());
    if let Some((bones, a)) = d.st.front.clone().filter(|f| f.1 > 0.001 && o.special.is_none()) {
        let kids = order_of(&d.st.order, |i| k.rig.elements[*i].bone.is_some_and(|b| bones.contains(&b) && !raised.as_ref().is_some_and(|r| r.1 >= 1.0 && r.0.contains(&b)))).into_iter().flat_map(|i| d.dressed(i, &order)).collect();
        runs[2].push(faded((a.min(1.0) * 1e3).round() / 1e3, kids)); // (one all but in is in: shapes under one another stay whole)
    }
    // (an arm raised beside the head: all of it over the head, but the shoulder where the body and the neck are, and a wing)
    if let Some((bones, a)) = raised {
        d.done.clear();
        let body: Vec<P> = o.top.as_ref().map_or(&k.sample_ring, |t| &t.ring).iter().map(|q| d.go(*q)).collect();
        let mut kids = vec![];
        for half in [is_upper as fn(usize) -> bool, is_fore] {
            for i in order_of(&d.st.order, |i| k.rig.elements[*i].bone.is_some_and(|b| half(b) && bones.contains(&b))) {
                let arm = d.dressed(i, &order);
                kids.extend(if half(upper(0)) && !body.is_empty() && !arm.is_empty() {
                    let b = k.rig.elements[i].bone.unwrap_or_default();
                    let wing: Vec<Vec<P>> = o.top.iter().map(|t| &t.wing[side_of(b)]).filter(|r| !r.is_empty()).map(|r| r.iter().map(|q| ap(&mul(&d.w[b], &inv(&k.rig.rest_w[b])), *q)).collect()).collect();
                    without(std::slice::from_ref(&body), without(&wing, arm))
                } else { arm });
            }
        }
        runs[2].push(faded((a.min(1.0) * 1e3).round() / 1e3, kids));
    }
    (Drawn { runs, names: d.names, bend: d.mv }, w)
}
/// shortToe (page.html)
fn short_toe(nodes: &[Node], x0: f64, g: f64) -> Nodes {
    let mut q = |p: P| if p[0] < x0 { [x0 - (x0 - p[0]) * g, p[1]] } else { p };
    each_path(nodes, &mut |p| vec![Node::Path(Path { d: D::new(p.d.iter().map(|s| s.map(&mut q)).collect()), ..p.clone() })])
}
/// turnedFeet (page.html): the shoe worn with a foot or both turned to the side, the front's drawing up to the middle of the
/// turn, from there the side's, its toe as short as the front's at first; None: as it is (no foot turned, or the item has no side of its own)
fn turned_feet(k: &Kit, o: &Outfit, foot: [f64; 2]) -> Option<Shoe> {
    if foot == [0.0; 2] { return None }
    let (front, alone) = (o.shoe.as_ref().unwrap_or(&k.sample_feet), o.shoe.is_some() && o.shoe_is_sock);
    let (side, sock) = (front.side.as_ref()?, o.sock());
    let under = sock.and_then(|s| s.side.as_ref());
    let mut out = Shoe { join: if alone { side.join } else { under.map_or(super::SIDE_JOIN, |u| u.join) }, ..front.clone() };
    for s in 0..2 {
        let (v, t) = (foot[s], foot[s].abs() * 2.0);
        if t < 1.0 { continue }
        let turn = |n: f64, x: f64, kids: Nodes| vec![at(&mul(&tr(ANKLE[s], 0.0), &mul(&[n, 0.0, 0.0, 1.0, 0.0, 0.0], &tr(-x, 0.0))), kids)];
        let (n, x0, g) = (-v.signum(), side.neck, (TOE_SHORT + (1.0 - TOE_SHORT) * (t - 1.0)).min(1.0));
        let short = |kids: Nodes| if g >= 1.0 { kids } else { short_toe(&kids, x0, g) };
        let mut kids = if side.shows == 0 { vec![] } else if let Some(u) = under { u.under.get(side.shows - 1).cloned().unwrap_or_default() } else {
            let skin = k.side_skin.get(side.shows - 1).cloned().unwrap_or_default();
            match sock.and_then(|s| s.fill.as_ref().map(|c| (s, c))) { Some((s, c)) => each_path(&skin, &mut |p| vec![Node::Path(Path { paint: Paint { fill: Some(c.clone()), name: s.named(c), ..p.paint.clone() }, ..p.clone() })]), None => skin }
        };
        if sock.is_some_and(|s| under.is_some() || s.fill.is_some()) { kids = o.owned("sock", kids) }
        if !alone { kids = o.owned(if under.is_some() { "under" } else { "foot" }, kids) }
        kids.extend(side.m.iter().cloned());
        kids = if alone { o.owned("sock", kids) } else { o.told(["data-shoe=\"L\"", "data-shoe=\"R\""][s], kids) };
        out.sides[s] = turn(n, ANKLE[0], short(kids));
        out.toe[s] = Some([v.signum(), ANKLE[s] - (ANKLE[0] - x0 + (side.tip - ANKLE[0] + x0) * g + 0.3) * n]);
        if alone { out.sock_foot[s] = Some(turn(n, ANKLE[0], short(o.owned("sock", side.foot.clone())))) }
    }
    Some(out)
}
/// Where what an avatar carries is drawn among the clothes (a mark: flat.rs `Leaf::item`): on the torso, in the left hand,
/// the right, both; under or over that bone's parts.
pub const ON_TORSO: usize = 0;
pub const IN_HAND: [usize; 2] = [1, 2];
pub const IN_BOTH: usize = 3;
fn item(on: usize, over: bool) -> Node {
    group(Group { what: Some(format!("{ITEM}{}", on * 2 + usize::from(over)).into()), kids: vec![Node::Path(Path::new(poly(&[[0.0; 2], [1.0, 0.0], [1.0; 2]]), Paint::default()))], ..Group::default() })
}
fn order_of(order: &[usize], keep: impl Fn(&usize) -> bool) -> Vec<usize> { order.iter().copied().filter(keep).collect() }

impl<'a> Draw<'a> {
    fn legs(&self) -> Option<&'a Legs> { self.o.legs.as_ref() }
    fn bottom(&self) -> &PelvisMove<'a> { self.bottom.get_or_init(|| PelvisMove::of(&self.k.rig, &self.w, &self.o.legs.as_ref().expect("with legs").bottom, false)) }
    fn skin(&self) -> &PelvisMove<'a> { self.skin.get_or_init(|| PelvisMove::of(&self.k.rig, &self.w, &self.o.legs.as_ref().expect("with legs").skin, false)) }
    fn moved(&self, skin: bool) -> &PelvisMove<'a> { if skin { self.skin() } else { self.bottom() } }
    fn lift(&self, l: &Leg, s: usize) -> f64 { lift_of(&self.k.rig, &self.w, l, s) }
    fn lifted(&self, b: usize) -> bool { is_calf(b) && self.legs().is_some_and(|l| self.lift(&l.skin, side_of(b)) > KNEE_LIFT) }
    fn at(&self, b: usize, kids: Nodes) -> Nodes { if kids.is_empty() { kids } else { vec![at(&self.w[b], kids)] } }
    fn cx(&self) -> f64 { self.k.rig.cx() }
    /// a point of the torso's drawing in the world
    fn go(&self, q: P) -> P { match &self.mv { Some(m) => m.go(q), None => ap(&self.w[TORSO], q) } }
    /// tuckedInto: the skirt the top goes into
    fn tucked_into(&self) -> Option<&'a Leg> { self.legs().map(|l| &l.bottom).filter(|l| l.skirt && self.o.top.as_ref().is_some_and(|t| !t.skirt_out)) }
    fn hem(&self) -> Option<&'a HemPieces> { self.o.top.as_ref().and_then(|t| t.hem.as_ref()) }
    fn sleeve(&self, b: usize) -> &[Node] { self.top.as_ref().map_or(&[], |t| &t.1.bone[b]) }
    fn placed(&self) -> Option<&'a Placed> { self.top.as_ref().map(|t| &t.0.placed) }
    /// how far down an arm hangs: 0-1
    fn hangs(&self, s: usize) -> f64 {
        let t = (deg(&self.w[upper(s)]) - deg(&self.w[TORSO]) + 540.0) % 360.0 - 180.0;
        ramp(way(s) * t, SIDE_LINE)
    }

    fn torso_moved(&self) -> Option<TorsoMove> {
        let (rig, h, top) = (&self.k.rig, self.hem()?, self.o.top.as_ref()?);
        let into = self.tucked_into().map(|l| (l.skirt_rows().0[0].first().map_or(0.0, |r| r.0 as f64), self.o.hold.long));
        let legs = self.legs().filter(|_| top.fitted && into.is_none());
        let sides = legs.and_then(|l| if l.bottom.skirt { Some(&l.bottom.skirt_rows().0) } else { l.bottom.sides.as_ref().map(|r| &r.out) }).filter(|s| !s[0].is_empty());
        let going = |w: &Worlds| -> Box<dyn Fn(P, usize) -> P + 'a> {
            let l = legs.expect("with sides");
            if l.bottom.skirt {
                let (m, shape) = (mul(&w[PELVIS], &l.bottom.rest[PELVIS]), SkirtShape::of(rig, w, &l.bottom, Some(&l.skin), None));
                Box::new(move |q, _| ap(&m, shape.at(q)))
            } else {
                let m = PelvisMove::of(rig, w, &l.bottom, false);
                Box::new(move |q, s| m.go(q, Some(s), None))
            }
        };
        let now = sides.map(|_| going(&self.w));
        let at_rest = || going(&rig.rest_w);
        let fit = sides.zip(now.as_ref()).zip(legs).map(|((sides, go), l)| Fitted { waist: sides[0][0].0 as f64, crotch: l.bottom.crotch, sides, go: &**go });
        torso_move(rig, &self.w, h, top.low, into, fit, &Fitted0 { kept: &self.o.hem_rest, go: &at_rest }, self.st.moving)
    }

    /// The legs' and shoes' places in the order, by what is worn.
    fn ordered(&mut self) {
        let Some(legs) = self.legs() else { return };
        let el = |i: &usize| (&self.k.rig.elements[*i].role, self.k.rig.elements[*i].bone.unwrap_or(PELVIS));
        let mut order = std::mem::take(&mut self.st.order);
        if self.top.is_some() {
            if let Some(t) = order.iter().position(|i| self.k.rig.elements[*i].bone == Some(TORSO)) {
                let (late, rest): (Vec<usize>, Vec<usize>) = order[t..].iter().partition(|i| { let (r, b) = el(i); matches!(r, Role::Pants | Role::Shoe) && !self.lifted(b) });
                order = [&order[..t], &late, &rest].concat();
            }
        }
        let front = |i: &usize| { let (r, b) = el(i); !legs.bottom.skirt && (*r == Role::Shoe || (*r == Role::Pants && is_calf(b))) && !self.lifted(b) };
        if !legs.bottom.skirt {
            let (calves, rest): (Vec<usize>, Vec<usize>) = order.iter().partition(|i| front(i));
            let k = rest.iter().rposition(|i| { let (r, b) = el(i); *r == Role::Pants && !self.lifted(b) }).map_or(0, |i| i + 1);
            let of = |s: usize| order_of(&calves, |i| side_of(el(i).1) == s);
            order = [&rest[..k], &of(0), &of(1), &rest[k..]].concat();
        }
        // (the sample's shoe over its own leg in every order: right after the part its bare leg is drawn with)
        for s in 0..2 {
            if legs.bottom.no_skin || self.hem_of(s) + HEM_LOW > SAMPLE_SHOE_TOP { continue }
            let up = self.lifted(calf(s));
            let mine = order_of(&order, |i| { let (r, b) = el(i); *r == Role::Shoe && side_of(b) == s });
            let leg = order.iter().position(|i| { let (r, b) = el(i); *r == Role::Pants && if up { b == calf(s) } else { b != PELVIS && side_of(b) == s } });
            let Some((leg, _)) = leg.zip(order.iter().position(|i| mine.contains(i))).filter(|(leg, shoe)| shoe < leg) else { continue };
            let after = order[leg];
            order.retain(|i| !mine.contains(i));
            let at = order.iter().position(|i| *i == after).map_or(0, |i| i + 1);
            order.splice(at..at, mine);
        }
        let last = order.iter().rev().copied().find(|i| { let (r, b) = el(i); *r == Role::Pants && !self.lifted(b) && !front(i) });
        (self.last_pants, self.st.order) = (last, order);
    }

    /// The clips the sleeves' halves go by (Name::Cap, Name::Band).
    fn sleeve_clips(&mut self) {
        let Some(v) = self.placed() else { return };
        for b in [3, 5, 4, 6] {
            let s = side_of(b);
            if v.band[s].is_some() && is_upper(b) { self.names.insert(Name::Band(b), clip_of(shapes(&v.base[b], &ID).collect())); }
            let Some(el) = v.elbow[s].as_ref().filter(|_| !v.base[b].is_empty()) else { continue };
            let into = inv(&self.w[b]);
            let round = fillet(&self.k.rig, &self.w, Some(el)).fill.into_iter().map(|d| (d, into, false));
            let clip = if v.whole[s] {
                clip_of([upper(s), fore(s)].iter().flat_map(|o| shapes(&v.base[*o], &mul(&into, &self.w[*o])).collect::<Vec<_>>()).chain(round).collect())
            } else {
                let f = fold_of(&self.w, el, b);
                let c = ap(&into, f.e);
                let wider = mul(&tr(c[0], c[1]), &mul(&[1.03, 0.0, 0.0, 1.03, 0.0, 0.0], &tr(-c[0], -c[1])));
                let q = |u: f64, v: f64| ap(&into, on(on(f.e, f.t, u), f.n, v));
                let cut = called("cut-", Clip::of(poly(&[q(-60.0, -0.2), q(60.0, -0.2), q(60.0, 60.0), q(-60.0, 60.0)])));
                let all: Vec<_> = shapes(&v.base[b], &wider).chain(round).collect();
                Arc::new(Clip { shapes: all, and: Some(cut), ..Clip::default() })
            };
            self.names.insert(Name::Cap(b), clip);
        }
    }

    // ------------------------------------------------------------ the torso
    /// v2Torso
    fn torso(&self) -> Nodes {
        let Some((top, _)) = &self.top else { return vec![] };
        let (Some(h), Some(mv)) = (&top.hem, &self.mv) else { return self.at(TORSO, top.placed.bone[TORSO].clone()) };
        let t = |q: P| ap(&self.w[TORSO], q);
        let ([l, r], mid, [ul, ur]) = (h.ends.map(|q| mv.go(q)), mv.go([self.cx(), if mv.bends() { h.hem } else { h.ends[0][1] }]), h.seams.map(|s| s[0]));
        let bends = |p: &[P]| {
            let mut q = p[1..p.len() - 1].to_vec();
            if self.tucked_into().is_some() && mv.held < h.hem { let i = q.iter().position(|r| r[1] > mv.held).unwrap_or(q.len()); q.insert(i, [side_at(p, mv.held), mv.held]) }
            q.into_iter().map(|q| Seg::L(mv.go(q))).collect::<Vec<_>>()
        };
        let mut cut = vec![Seg::M(t([ul[0] - 1000.0, ul[1]])), Seg::L(mv.go(ul))];
        cut.extend(bends(&h.profiles[0]));
        cut.extend([Seg::L(l), Seg::Q(std::array::from_fn(|k| 2.0 * mid[k] - (l[k] + r[k]) / 2.0), r)]);
        cut.extend(bends(&h.profiles[1]).into_iter().rev());
        cut.extend([mv.go(ur), t([ur[0] + 1000.0, ur[1]]), t([ur[0] + 1000.0, ur[1] - 1000.0]), t([ul[0] - 1000.0, ul[1] - 1000.0])].map(Seg::L));
        cut.push(Seg::Z);
        let kids = h.pieces.iter().enumerate().map(|(i, c)| {
            let by = top.smalls.get(i).copied().flatten().filter(|_| mv.fitted()).map(|c| sub(mv.go(c), mv.plain(c)));
            let mut put = |q: P| match by { Some(b) => on(mv.plain(q), b, 1.0), None => mv.go(q) };
            let mut d = Vec::new();
            for r in &c.rings {
                d.push(Seg::M(put(r.pts[0])));
                let mut k = 1;
                while k < r.pts.len() {
                    match r.curves.iter().find(|c| c.kept && c.at == k) {
                        Some(c) => { d.push(match c.ctrl[..] { [a, b] => Seg::C(a, b, c.p1), _ => Seg::Q(c.ctrl[0], c.p1) }.map(&mut put)); k += c.n }
                        None => { d.push(Seg::L(put(r.pts[k]))); k += 1 }
                    }
                }
                d.push(Seg::Z);
            }
            Node::Path(Path { tag: c.tag, ..Path::new(Arc::new(d), c.paint.clone()) })
        }).collect();
        vec![clipped(Clip::of(Arc::new(cut)), kids)]
    }

    /// edged: what is drawn along an arm's side, only on its side of the seam
    fn edged(&self, nodes: Nodes) -> Nodes {
        let mut out = Vec::new();
        for n in nodes {
            let Node::Group(g) = n else { out.push(n); continue };
            let mut run: Nodes = vec![];
            let whole = g.clip.is_some(); // (bent: its paths are in the world; else each is in the torso's space)
            for k in &g.kids {
                match k {
                    Node::Path(p) if p.tag.edge.is_some() => {
                        let name = Name::Edge(p.tag.edge.unwrap_or(0));
                        if whole { run.push(named(name, vec![k.clone()])) } else {
                            out.push(group(Group { kids: std::mem::take(&mut run), ..(*g).clone() }));
                            out.push(named(name, vec![at(&g.m, vec![k.clone()])]));
                        }
                    }
                    k => run.push(k.clone()),
                }
            }
            out.push(group(Group { kids: run, ..*g }));
        }
        out
    }

    /// outlined: the outline's lines, not drawn where an arm lies along them (nor over the strips it is drawn on)
    fn outlined(&self, nodes: Nodes) -> Nodes {
        let Some((top, sl)) = &self.top else { return nodes };
        let Some((strips, m)) = &top.placed.strips else { return nodes };
        let s = if self.mv.is_none() { inv(&self.w[TORSO]) } else { ID };
        let (strips, place) = match self.mv.as_ref().filter(|m| m.fitted()) {
            Some(mv) => {
                let c = cut_path(&Path { m: *m, ..Path::new(strips.clone(), Paint::default()) }, ALL, 0.5, false);
                (Arc::new(c.rings.iter().flat_map(|r| poly(&r.pts.iter().map(|q| mv.go(*q)).collect::<Vec<_>>()).to_vec()).collect()), ID)
            }
            None => (strips.clone(), mul(&mul(&s, &self.w[TORSO]), m)),
        };
        let mut off = path("M-1000 -1000H2000V2000H-1000Z").unwrap_or_default();
        off.extend(strips.iter());
        let arm = |side: usize| -> Vec<(D, M, bool)> {
            [upper(side), fore(side)].iter().flat_map(|o| shapes(&sl.bone[*o], &mul(&s, &self.w[*o])).collect::<Vec<_>>())
                .chain(fillet(&self.k.rig, &self.w, top.placed.elbow[side].as_ref()).fill.into_iter().map(|d| (d, s, false))).collect()
        };
        let a = [self.hangs(0), self.hangs(1)];
        let mut all = vec![(Arc::new(off), place, true)];
        for side in 0..2 { if a[side] == 1.0 { all.extend(arm(side)) } }
        let mut clips = vec![(called("outline-", clip_of(all)), 1.0)];
        for side in 0..2 {
            if a[side] > 0.0 && a[side] < 1.0 { clips.push((Arc::new(Clip { shapes: arm(side), and: Some(clip_of(vec![(strips.clone(), place, false)])), ..Clip::default() }), a[side])) }
        }
        each_path(&nodes, &mut |p| if !p.tag.outline { vec![Node::Path(p.clone())] } else {
            clips.iter().map(|(c, opacity)| group(Group { clip: Some(ClipRef::Here(c.clone())), opacity: *opacity, kids: vec![Node::Path(p.clone())], ..Group::default() })).collect()
        })
    }

    fn flares(&self) -> Nodes {
        let Some((top, sl)) = &self.top else { return vec![] };
        (0..2).filter_map(|s| {
            let (f, b) = (top.placed.flare[s].as_ref()?, upper(s));
            let mut arm: Vec<_> = if sl.bone[b].is_empty() { shapes(&self.skin_upper(s, sl.skin_from[s]), &ID).collect() } else { vec![] };
            arm.extend(shapes(if sl.bone[b].is_empty() { &self.k.skin.bone[b] } else { &sl.bone[b] }, &self.w[b]));
            Some(clipped(clip_of(arm), self.at(TORSO, vec![Node::Path(f.clone())])))
        }).collect()
    }

    /// The torso as drawn, all its lines on it.
    fn whole_torso(&self) -> Arc<Nodes> {
        self.body.get_or_init(|| {
            let Some((top, _)) = &self.top else { return Arc::default() };
            let mut all = match top.neck.as_ref().and_then(|n| n.1.clone()) {
                Some(d) => self.at(TORSO, vec![Node::Path(Path::new(d, Paint { stroke: Some(SKIN.into()), width: Some(0.8), ..Paint::fill(SKIN) }))]),
                None => vec![],
            };
            all.extend(self.edged(self.torso()));
            all.extend(self.flares());
            let mut all = self.outlined(all);
            if let Some(belly) = &top.belly {
                let mut kids = belly.clone();
                let bent = |s: usize| { let (t, c) = (&self.w[thigh(s)], &self.w[calf(s)]); t[0] * c[0] + t[1] * c[1] < KNEE_FOLDED.to_radians().cos() };
                if bent(0) && bent(1) {
                    let mut fill = None;
                    all_paths(belly, &ID, &mut |p, _| fill = fill.take().or(p.paint.fill.clone()));
                    let d = path("M86.8 191.5L89 190L93 193.5L91.3 194.9L88.7 193.7L86.8 193ZM113.2 191.5L111 190L107 193.5L108.7 194.9L111.3 193.7L113.2 193Z");
                    kids.push(drawn(d.unwrap_or_default(), Paint { fill, ..Paint::default() }));
                }
                all.extend(self.at(TORSO, kids));
            }
            Arc::new(all)
        }).clone()
    }

    // ------------------------------------------------------------ the skin under the clothes
    fn skin_upper(&self, s: usize, from: Option<f64>) -> Nodes {
        let Some(from) = from else { return vec![] };
        let (k, m) = (&self.k.arms[s], &self.w[upper(s)]);
        let (e, sh) = (ap(m, k.elbow), ap(m, on(k.elbow, k.d, -from)));
        let u = unit(sub(sh, e));
        let n = [-u[1] * k.half, u[0] * k.half];
        let mut d = vec![Seg::M(on(e, n, 1.0)), Seg::L(on(sh, n, 1.0))];
        arc(on(sh, n, 1.0), k.half, k.half, 0.0, false, false, on(sh, n, -1.0), &mut d);
        d.push(Seg::L(on(e, n, -1.0)));
        arc(on(e, n, -1.0), k.half, k.half, 0.0, false, false, on(e, n, 1.0), &mut d);
        d.push(Seg::Z);
        vec![drawn(d, Paint::fill(SKIN))]
    }

    fn body_skin(&self) -> Nodes {
        let Some((top, sl)) = &self.top else { return vec![] };
        let crop = top.hem.as_ref().is_some_and(|h| h.hem < SKIN_SIDE[1]);
        let mut skin: Nodes = vec![];
        for s in 0..2 {
            let b = upper(s);
            if self.k.skin.bone[b].is_empty() { continue }
            skin.extend(self.at(b, vec![clipped(called("skin-upper", Clip::of(Arc::new(self.k.arms[s].band(self.k.arms[s].half, -60.0, 60.0)))), self.k.skin.bone[b].clone())]));
        }
        let mut torso = self.k.skin.bone[TORSO].clone();
        if crop { torso.push(drawn(path("M90.05 177H109.8L109.95 179.5L107 185.6H93L89.9 179.5Z").unwrap_or_default(), Paint::fill(SKIN))) }
        skin.extend(self.at(TORSO, torso));
        let mut cloth = self.torso();
        for b in [3, 5] {
            cloth.extend(self.at(b, sl.bone[b].clone()));
            if !sl.bone[b].is_empty() { cloth.extend(self.at(b, top.placed.anchor[b].clone())) }
        }
        let bare = |n: &[Node]| each_path(n, &mut |p| if p.paint.clear() { vec![] } else { vec![Node::Path(Path { paint: Paint::default(), ..p.clone() })] });
        let filled = |c: &str, kids: Nodes| group(Group { fill: Some(c.into()), kids, ..Group::default() });
        let back = inv(&self.k.rig.rest_w[TORSO]);
        let rect = |c: &str, x: f64, y: f64, x1: f64, y1: f64, m: M| Node::Path(Path { m, ..Path::new(poly(&[[x, y], [x1, y], [x1, y1], [x, y1]]), Paint::fill(c)) });
        let mut mask = vec![group(Group { grow: vec![-SKIN_THIN, SKIN_THIN + SKIN_UNDER_CLOTH], kids: vec![filled("#fff", bare(&skin)), filled("#000", bare(&cloth))], ..Group::default() })];
        let mut over = vec![rect("#fff", 95.0, 128.0, 105.0, 158.0, back)];
        if sl.bone[3].is_empty() && sl.bone[5].is_empty() { over.push(rect("#fff", 80.0, 138.0, 120.0, 159.0, back)) }
        if !(top.torso.is_empty() || crop) {
            let ([y0, _, half], cx) = (SKIN_SIDE, self.cx());
            over.extend([rect("#000", 0.0, y0, cx - half, 300.0, ID), rect("#000", cx + half, y0, 200.0, 300.0, ID)]);
        }
        mask.extend(self.at(TORSO, over));
        vec![group(Group { mask: Some(Arc::new(Mask::Drawn(mask))), mark: Some("data-skin=\"body\"".into()), kids: skin, ..Group::default() })]
    }

    // ------------------------------------------------------------ the arms' lines
    fn creased(&mut self) -> Nodes {
        let mut out = vec![];
        let Some(v) = self.placed() else { return out };
        for s in 0..2 {
            let Some(c) = v.crease[s].filter(|_| self.done.contains(&("torso", 0)) && self.done.contains(&("sleeve", upper(s)))) else { continue };
            if !self.done.insert(("crease", s)) { continue }
            // (not where the arm's own edge comes over the body: upper_over draws that by it)
            if !self.done.contains(&("sleeve", fore(s))) && self.arm_edge(s).is_some_and(|e| e.2.is_some()) { continue }
            let a = self.hangs(s);
            let [p, mut q] = c.map(|c| self.go(c));
            if a == 0.0 { continue }
            if !v.apart { q = on(q, sub(q, p), CREASE_ON / hyp(p, q)) }
            let (into, fore_in) = (inv(&self.w[upper(s)]), inv(&self.w[fore(s)]));
            let hit = |i: usize| { let t = mix(p, q, i as f64 / 60.0); let t = [t[0] + 0.15 * way(s), t[1]];
                in_cloth(self.sleeve(upper(s)), ap(&into, t)) || in_cloth(self.sleeve(fore(s)), ap(&fore_in, t)) };
            let (Some(_), Some(last)) = ((0..=60).find(|i| hit(*i)), (0..=60).rev().find(|i| hit(*i))) else { continue };
            if last < 60 { q = mix(p, q, (last as f64 / 60.0 - BEHIND_LINE / 2.0 / hyp(p, q)).max(0.0)) }
            let line = drawn(vec![Seg::M(p), Seg::L(q)], Paint { round: true, ..black(BEHIND_LINE, 0.15 * a) });
            out.push(group(Group { what: Some("crease".into()), kids: vec![line], ..Group::default() }));
        }
        out
    }

    /// seamed: an arm's half with its armpit's seam
    fn seamed(&mut self, b: usize) -> Nodes {
        let (s, own) = (side_of(b), self.sleeve(b).to_vec());
        let Some(v) = self.placed().filter(|_| is_upper(b)) else { return own };
        let Some(seam) = &v.seam[s] else { return own };
        let (w, rig, wy) = (&self.w, &self.k.rig, -way(s));
        let m = mul(&inv(&w[b]), &w[TORSO]);
        let low = seam.low.unwrap_or([seam.pit[0], seam.pit[1] + 1.0]);
        let (mut p, q, up) = (ap(&m, seam.pit), ap(&m, seam.out), ap(&m, [2.0 * seam.pit[0] - low[0], 2.0 * seam.pit[1] - low[1]]));
        let (e, o) = (rig.pivots[fore(s)], rig.pivots[b]);
        let arm = (e[1] - o[1]).atan2(e[0] - o[0]);
        let off = (((q[1] - p[1]).atan2(q[0] - p[0]) - arm) * wy).to_degrees();
        let off = (off + 90.0).rem_euclid(360.0) - 90.0;
        let t = arm + wy * off.max(SEAM_ARM).to_radians();
        let c = [t.cos(), t.sin()];
        let d = [c[0] * 200.0, c[1] * 200.0];
        let k = if (e[0] - p[0]) * -d[1] + (e[1] - p[1]) * d[0] > 0.0 { -1.0 } else { 1.0 };
        let n = [-d[1] * k, d[0] * k];
        let u = sub(up, p);
        if let Some(el) = v.elbow[s].as_ref().filter(|_| cross(u, sub(e, o)) * wy < 0.0) {
            let rise = el.lines.iter().map(|l| { let g = sub(l.u1, l.u0); let c = cross(u, g); if c.abs() < 1e-6 { 0.0 } else { cross(sub(l.u0, p), g) / c } }).fold(f64::INFINITY, f64::min);
            if rise > 0.0 { p = on(p, u, rise) }
        }
        let Some((h, paint)) = &seam.line else {
            let clip = called(["seam-upperL-", "seam-upperR-"][s], Clip::of(poly(&[on(p, d, -1.0), on(p, d, 1.0), on(on(p, d, 1.0), n, 1.0), on(on(p, d, -1.0), n, 1.0)])));
            return each_path(&own, &mut |p| if p.tag.seam { vec![clipped(clip.clone(), vec![Node::Path(p.clone())])] } else { vec![Node::Path(p.clone())] });
        };
        if let Some(mv) = &self.mv { p = ap(&inv(&w[b]), mv.go(ap(&mul(&inv(&w[TORSO]), &w[b]), p))) }
        let (l, v, a) = (hyp(p, q), [-c[1], c[0]], unit(u));
        let side = cross(a, c);
        let on2 = |k: f64, z: f64| [p[0] + v[0] * k * h + c[0] * z, p[1] + v[1] * k * h + c[1] * z];
        let from = |k: f64| on2(k, (h * if side > 0.0 { 1.0 } else if side < 0.0 { -1.0 } else { 0.0 } - k * h * cross(a, v)) / side);
        let i = if dot(u, v) > 0.0 { 1.0 } else { -1.0 };
        let z = |k: f64, l: f64| ap(&w[b], on2(k, l));
        let edge = called(["edge-L-", "edge-R-"][s], Clip::of(poly(&[z(i, -200.0), z(i, 200.0), z(-i * 800.0, 200.0), z(-i * 800.0, -200.0)])));
        let d = vec![Seg::M(from(-1.0)), Seg::L(on2(-1.0, l)), Seg::C(on2(-1.0, l + h * 4.0 / 3.0), on2(1.0, l + h * 4.0 / 3.0), on2(1.0, l)), Seg::L(from(1.0)), Seg::Z];
        let line = clipped(called(["seam-upperL-", "seam-upperR-"][s], clip_of(shapes(&own, &ID).collect())), vec![drawn(d, paint.clone())]);
        self.names.insert(Name::Edge(s), edge);
        own.into_iter().chain([line]).collect()
    }

    /// behindLine: the shade round the body on an arm behind it
    fn behind_line(&mut self, b: usize) -> Nodes {
        let Some((top, _)) = &self.top else { return vec![] };
        let (v, s, torso) = (&top.placed, side_of(b), self.done.contains(&("torso", 0)));
        let over = if top.belly.is_some() && self.behind && torso && is_fore(b) { self.hangs(s) } else { 0.0 };
        if (torso && over == 0.0) || self.in_front || top.torso.is_empty() || v.strips.is_some() || v.seam[0].as_ref().is_some_and(|s| s.line.is_some()) || v.apart { return vec![] }
        if self.st.front.as_ref().is_some_and(|f| f.1 > 0.001 && f.0.contains(&fore(s))) { return vec![] }
        let mut under: Vec<_> = shapes(self.sleeve(b), &self.w[b]).collect();
        if self.done.contains(&("sleeve", if is_fore(b) { upper(s) } else { fore(s) })) { under.extend(fillet(&self.k.rig, &self.w, v.elbow[s].as_ref()).fill.into_iter().map(|d| (d, ID, false))) }
        let ring = clipped(called("behind-", clip_of(under)), vec![Node::Ring { of: self.whole_torso(), width: BEHIND_LINE, alpha: v.behind }]);
        self.behind = true;
        if !is_upper(b) { return vec![if over != 0.0 { faded(over, vec![ring]) } else { ring }] }
        let (s0, e) = (ap(&self.w[b], self.k.rig.pivots[b]), ap(&self.w[fore(s)], self.k.rig.pivots[fore(s)]));
        let own = v.crease[s].filter(|_| self.hangs(s) == 1.0).map(|c| ap(&self.w[TORSO], c[0]));
        if own.is_some() { self.done.insert(("crease", s)); }
        let (m, d) = (own.unwrap_or(mix(s0, e, 0.5)), sub(e, s0));
        let len = hyp(s0, e);
        let u = [d[0] * 400.0 / len, d[1] * 400.0 / len];
        let n = [-u[1], u[0]];
        let half = poly(&[on(m, n, 1.0), on(on(m, n, 1.0), u, 1.0), on(on(m, n, -1.0), u, 1.0), on(m, n, -1.0)]);
        let g = on(m, d, if own.is_some() { 0.5 } else { BEHIND_FADE } / len);
        vec![group(Group { mask: Some(Arc::new(Mask::Fade(m, g, half))), kids: vec![ring], ..Group::default() })]
    }

    fn hem_down(&self, s: usize) -> Nodes {
        let Some((h, paint)) = self.placed().and_then(|v| v.sleeve_hem[s].as_ref()) else { return vec![] };
        let (k, m) = (&self.k.arms[s], mul(&inv(&self.w[TORSO]), &self.w[upper(s)]));
        let (dx, dy) = (m[0] * k.d[0] + m[2] * k.d[1], m[1] * k.d[0] + m[3] * k.d[1]);
        let e = HEM_DOWN * ease(ramp(dx.abs().atan2(dy).to_degrees(), HEM_ARM));
        if e < 0.01 { return vec![] }
        let d = poly(&[h[0], on(h[0], k.d, e), on(h[1], k.d, e), on(h[1], k.d, -1.0), on(mix(h[0], h[1], 0.5), k.d, -1.0)]);
        self.at(upper(s), vec![Node::Path(Path::new(d, paint.clone()))])
    }

    // ------------------------------------------------------------ where the legs and the top end by one another
    fn hangs01(&self, s: usize) -> f64 { 1.0 - ramp(hip_turn(&self.w, s), HEM_HIP_TURN) }
    /// how far a leg is lifted past the thigh's end and hangs: 0-1 (pastKnee, pastSide)
    fn up(&self, s: usize) -> f64 {
        match self.legs() { Some(l) if !l.bottom.skirt && l.skin.knee_span[s].is_some() => ((self.lift(&l.skin, s) - THIGH_IN[0]) / (THIGH_IN[1] - THIGH_IN[0])).min(1.0) * self.hangs01(s), _ => 0.0 }
    }
    fn past_knee(&self) -> Vec<Vec<P>> {
        let Some(legs) = self.legs() else { return vec![] };
        (0..2).filter_map(|s| {
            let (n, [x0, x1, y]) = (self.up(s), legs.skin.knee_span[s]?);
            if n <= 0.01 { return None }
            let (m, o) = (mul(&self.w[calf(s)], &legs.skin.rest[calf(s)]), 20.0 * way(s));
            let x = if s == 0 { x0 + 1.0 } else { x1 - 1.0 } + o * (1.0 - n);
            Some([[x, y - 2.0], [x + o, y - 2.0], [x + o, y + 40.0], [x, y + 40.0]].iter().map(|q| ap(&m, *q)).collect())
        }).collect()
    }
    fn past_side(&self) -> Vec<Vec<P>> {
        let (Some(legs), Some(h)) = (self.legs(), self.hem()) else { return vec![] };
        (0..2).filter_map(|s| {
            let (n, skin) = (self.up(s), legs.skin.knee_span[s]?);
            if n <= 0.01 { return None }
            let span = if legs.bottom.hem[s].unwrap_or(1e9) > skin[2] + 8.0 { legs.bottom.knee_span[s].unwrap_or(skin) } else { skin };
            let (d, y, m) = (way(s), span[2], mul(&self.w[calf(s)], &legs.skin.rest[calf(s)]));
            let (back, top) = (inv(&m), self.go(h.profiles[s][0]));
            let past = (0..40).map(|i| h.hem - i as f64).map(|v| ap(&back, self.go([side_at(&h.profiles[s], v), v]))).filter(|q| q[1] > y && q[1] < y + 8.0).map(|q| (q[0] - span[s]) * d).fold(0.0, f64::max);
            if past == 0.0 { return None }
            let x = span[s] - d + d * (past + 1.0) * (1.0 - n);
            let mut ring = vec![top];
            ring.extend([[x, y + 2.0], [x, y + 40.0], [x + 20.0 * d, y + 40.0]].map(|q| ap(&m, q)));
            ring.push([top[0] + 20.0 * d, top[1]]);
            Some(ring)
        }).collect()
    }
    fn past_hem(&self) -> Vec<Vec<P>> {
        let (Some(legs), Some(h)) = (self.legs().filter(|_| self.tucked_into().is_none()), self.hem()) else { return vec![] };
        let waist = legs.bottom.sides.as_ref().and_then(|x| x.out[0].first()).map(|r| r.0 as f64);
        let over = waist.map_or(6.0, |y| ((2.0 * (h.hem - y)).ceil() / 2.0 + 1.0).max(6.0));
        (0..2).filter_map(|s| {
            let n = self.hangs01(s);
            if self.lift(&legs.skin, s) > KNEE_LIFT || n <= 0.01 { return None }
            let down = (legs.bottom.hem[s].unwrap_or(1e9) - 6.0 - h.hem).clamp(0.0, 5.0);
            let (o, low, up, end) = (4.0 * way(s), h.hem - 6.0 * (1.0 - n), 6.0 + (over - 6.0) * n, h.ends[s]);
            let mut ring: Vec<P> = (0..(2.0 * up).ceil() as usize).map(|i| h.hem - up + i as f64 / 2.0).filter(|y| *y < low).map(|y| [side_at(&h.profiles[s], y) - way(s) * 0.1, y]).collect();
            ring.push(if n == 1.0 { end } else { [side_at(&h.profiles[s], low), low] });
            ring.extend([[end[0] + 3.0 * o, low + 3.0 * down * n], [end[0] + 3.0 * o, h.hem - up]]);
            Some(ring.into_iter().map(|q| self.go(q)).collect())
        }).collect()
    }
    fn past(&self, nodes: Nodes) -> Nodes { without(&[self.past_knee(), self.past_hem()].concat(), nodes) }
    fn sit_waist(&self, nodes: Nodes) -> Nodes {
        let (up, Some(h), Some(sides)) = (SIT_WAIST * sat_of(&self.w), self.hem(), self.legs().and_then(|l| l.bottom.sides.as_ref())) else { return nodes };
        if up < 0.01 || h.hem < sides.out[0].first().map_or(0.0, |r| r.0 as f64) - 2.0 { return nodes }
        let (l, r, y) = (h.ends[0][0], h.ends[1][0], h.hem);
        let ring = [[l + 0.3, y - 3.0], [l + 0.3, y], [l + 4.0, y + 4.0], [r - 4.0, y + 4.0], [r - 0.3, y], [r - 0.3, y - 3.0]].map(|q| self.go(q));
        let raised = at(&tr(up * self.w[PELVIS][1], -up * self.w[PELVIS][0]), nodes.clone());
        [clipped(Clip::of(poly(&ring)), vec![raised])].into_iter().chain(nodes).collect()
    }

    // ------------------------------------------------------------ a leg
    fn knee_cap(&self, l: &Leg, s: usize, from: Option<f64>, skin: bool) -> Nodes {
        let (Some(span), lift, c) = (l.knee_span[s], self.lift(l, s), calf(s)) else { return vec![] };
        if l.bone[thigh(s)].is_empty() || lift <= KNEE_LIFT || from.is_some_and(|f| f > span[2]) { return vec![] }
        let m = mul(&self.w[c], &l.rest[c]);
        let mut kids = vec![at(&inv(&l.rest[thigh(s)]), l.bone[thigh(s)].nodes())];
        if skin { kids.push(drawn(poly(&[[span[0], span[2] - 1.0], [span[1], span[2] - 1.0], [span[1], span[2] + 1.0], [span[0], span[2] + 1.0]]).to_vec(), Paint::fill(SKIN))) }
        let cap = vec![at(&m, vec![clipped(self.cap_clip(span, lift), kids)])];
        match from { Some(f) => vec![clipped(below(m, f), cap)], None => cap }
    }
    fn cap_clip(&self, span: [f64; 3], lift: f64) -> Arc<Clip> {
        let rx = (span[1] - span[0]) / 2.0;
        called("cap-calf-", Clip::of(Arc::new(ellipse((span[0] + span[1]) / 2.0, span[2], rx, lift.min(rx * KNEE_CAP)))))
    }

    /// legLayer. `skin`: the bare leg's; `hem`: only under it; `cut`: a sock's part of the bare leg
    fn leg_layer(&mut self, skin: bool, b: usize, hem: Option<f64>, cut: Option<bool>) -> Nodes {
        let Some(legs) = self.legs() else { return vec![] };
        let l = if skin { &legs.skin } else { &legs.bottom };
        let (s, c) = (side_of(b), calf(side_of(b)));
        let lift = self.lift(l, s);
        let whole = !l.raw[thigh(s)].is_empty() && !l.raw[c].is_empty() && lift <= KNEE_LIFT;
        let bare = whole && hem.is_some_and(|h| h <= l.knee_y[s].unwrap_or(-1e9));
        let blended = hem.is_none() && !l.raw[c].is_empty() && lift <= KNEE_LIFT;
        let knee = if blended || bare || lift > KNEE_LIFT || hem.is_some_and(|h| h > l.knee_y[s].unwrap_or(-1e9)) { None } else { l.knee[s].as_ref() };
        let mut fill: Nodes = vec![];
        if self.done.insert((if skin { "kneeS" } else { "kneeB" }, s)) {
            if let Some((el, paint)) = knee { fill = fillet(&self.k.rig, &self.w, Some(el)).fill.into_iter().map(|d| Node::Path(Path::new(d, paint.clone()))).collect() }
        }
        let own = mul(&self.w[b], &l.rest[b]);
        let knee_end = l.knee_span[s].filter(|_| is_thigh(b) && lift > KNEE_LIFT).map(|k| {
            let at = ap(&inv(&own), ap(&mul(&self.w[c], &l.rest[c]), [(k[0] + k[1]) / 2.0, k[2]]));
            (at, (k[1] - k[0]) / 2.0)
        });
        let mut half = if is_calf(b) { self.knee_cap(l, s, hem.filter(|_| cut == Some(true)), skin && cut.is_none()) } else { vec![] };
        if bare {
            if is_thigh(b) {
                let kids = bare_leg(self.moved(skin), l, s).into_iter().map(|(p, r)| Node::Path(Path::new(rings_d(&r), p))).collect();
                half.push(clipped(self.hem_clip(skin, l, s, hem.unwrap_or(0.0)), kids));
            }
        } else if let Some(hem) = hem.filter(|_| !l.bone[b].is_empty()) {
            let less = if lift > KNEE_LIFT { 0.0 } else { SKIN_LESS - (SKIN_KNEE - (hem - l.knee_y[s].unwrap_or(0.0))).max(0.0) * if l.bare { self.moved(skin).corner[s] } else { 0.0 } };
            let mut kids = l.bone[b].nodes();
            if let Some((p, r)) = knee_end { kids.push(Node::Path(Path { m: l.rest[b], ..Path::new(Arc::new(ellipse(p[0], p[1], r, r)), Paint::fill(SKIN)) })) }
            half.extend(self.at(b, vec![clipped(called(["hem-L-", "hem-R-"][s], below(l.rest[b], hem + less)), kids)]));
        } else if !l.raw[b].is_empty() {
            let (cap, pat) = (!half.is_empty(), &l.pat[thigh(s)]);
            half.extend(self.thigh(skin, l, b, false));
            if let Some(span) = l.knee_span[s].filter(|_| cap && !pat.is_empty() && !pat.clear()) {
                half.push(at(&mul(&self.w[c], &l.rest[c]), vec![clipped(self.cap_clip(span, lift), pat.nodes())]));
            }
        } else { half.extend(self.at(b, l.bone[b].nodes())) }
        if !l.seam[b].is_empty() && cut.is_none() {
            let near = [thigh(1 - s), calf(1 - s)].iter().flat_map(|q| shapes(&l.near[*q].nodes(), &self.w[*q]).collect::<Vec<_>>()).collect();
            let seam = if l.raw_seam[b].is_empty() { self.at(b, l.seam[b].nodes()) } else { self.thigh(skin, l, b, true) };
            half.push(clipped(clip_of(near), seam));
        }
        if let Some(r) = l.sides.as_ref().filter(|r| !skin && is_thigh(b) && lift >= KNEE_LIFT && !r.out[s].is_empty()) {
            half = without(&[self.over_hip(l, r.out[s][0].0 as f64 + 1.0)], half);
        }
        if let Some(([x, y], r)) = knee_end.filter(|_| !half.is_empty()) {
            let mut d = vec![Seg::M([-1000.0, -1000.0]), Seg::L([1000.0, -1000.0]), Seg::L([1000.0, y]), Seg::L([x + r, y])];
            arc([x + r, y], r, r, 0.0, false, true, [x - r, y], &mut d);
            d.extend([Seg::L([-1000.0, y]), Seg::Z]);
            half = vec![clipped(clip_of(vec![(Arc::new(d), own, false)]), fill.drain(..).chain(half).collect())];
        }
        if let Some(span) = legs.skin.knee_span[s].filter(|_| is_thigh(b) && !half.is_empty() && self.lift(&legs.skin, s) > THIGH_IN[0]) {
            let (k, x) = (thigh_in(&self.k.rig, &self.w, &legs.skin, s), (span[0] + span[1]) / 2.0);
            half = vec![at(&mul(&own, &mul(&[k, 0.0, 0.0, 1.0, x * (1.0 - k), 0.0], &inv(&own))), fill.drain(..).chain(half).collect())];
        }
        fill.extend(half);
        if skin || fill.is_empty() { fill } else { vec![group(Group { what: Some(BONES[b].into()), kids: fill, ..Group::default() })] }
    }
    /// all over a height of the hips, in the world
    fn over_hip(&self, l: &Leg, y: f64) -> Vec<P> {
        let m = mul(&self.w[PELVIS], &l.rest[PELVIS]);
        [[-200.0, y], [400.0, y], [400.0, y - 200.0], [-200.0, y - 200.0]].iter().map(|q| ap(&m, *q)).collect()
    }
    fn hem_clip(&self, skin: bool, l: &Leg, s: usize, hem: f64) -> Arc<Clip> {
        let ([x0, x1, _], knee, m) = (l.knee_span[s].unwrap_or_default(), l.knee_y[s].unwrap_or(0.0), self.moved(skin));
        let (x0, x1, y0, y1) = (x0 - HEM_CLIP_PAD, x1 + HEM_CLIP_PAD, hem.max(self.k.rig.pivots[HEAD][1]), knee + HEM_CLIP_DOWN);
        let c = cut_path(&Path::new(poly(&[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]), Paint::default()), ALL, FINE, false);
        called(["hem-L-", "hem-R-"][s], Clip::of(moved_d(&c, &|q| m.go(q, Some(s), Some(q[1] > knee)))))
    }

    /// v2Thigh
    fn thigh(&self, skin: bool, l: &Leg, b: usize, seam: bool) -> Nodes {
        let (s, on_calf, mv, rig) = (side_of(b), is_calf(b), self.moved(skin), &self.k.rig);
        let moved_by = |raw: &Markup, calf: bool| -> Nodes { raw.cut(ALL, FINE, false).iter().map(|c| moved(c, &|q| mv.go(q, Some(s), Some(calf)))).collect() };
        if seam { return moved_by(&l.raw_seam[b], on_calf) }
        if l.stripes.is_none() || l.raw_base[b].is_empty() || (on_calf && self.lift(l, s) > KNEE_LIFT) { return moved_by(&l.raw[b], on_calf) }
        let mut base = moved_by(&l.raw_base[b], on_calf);
        let Some(lay) = StripeMove::of(rig.cx(), l, &PelvisMove::of(rig, &self.w, l, true)).filter(|_| !l.pat[b].is_empty()) else { return base };
        let (t, c) = (&l.pat[thigh(s)], &l.pat[calf(s)]);
        if let Some(ky) = l.knee_y[s].filter(|_| (t.clear() || c.clear()) && self.lift(l, s) <= KNEE_LIFT) {
            let mut pat = laid(l, t, &|q, a, b| lay.lay([q[0], q[1].min(ky)], a, b), Some(s), &|_| true);
            pat.extend(laid(l, c, &|q, a, _| lay.lay([q[0], q[1].max(ky)], a, false), Some(s), &|_| true));
            return [base.clone(), patterned(pat, &base)].concat();
        }
        let mut all: Nodes = [thigh(s), calf(s)].iter().flat_map(|b| moved_by(&l.raw_base[*b], is_calf(*b))).collect();
        all.extend(l.pelvis_base.cut(if mv.all { ALL } else { l.crotch - PELVIS_BAND }, FINE, false).iter().map(|c| moved(c, &|q| mv.go(q, None, None))));
        base.extend(patterned(laid(l, &l.pat[b], &|q, a, b| lay.lay(q, a, b), Some(s), &|_| true), &all));
        base
    }

    /// v2Pelvis
    fn pelvis(&self) -> Nodes {
        let Some(legs) = self.legs() else { return vec![] };
        let (l, rig, mv) = (&legs.bottom, &self.k.rig, self.bottom());
        let y0 = l.sides.as_ref().and_then(|r| r.out[0].first()).map_or(0.0, |r| r.0 as f64);
        let y1 = match (l.brief.first(), l.brief.last()) { (Some(a), Some(b)) => l.crotch.min(a[1]).min(b[1]), _ => l.crotch };
        let hips: Sides<(f64, M, M, f64)> = [0, 1].map(|s| {
            let ([a, b, _], k) = (legs.skin.knee_span[s].filter(|_| l.sides.is_some())?, thigh_in(rig, &self.w, &legs.skin, s));
            let t = mul(&self.w[thigh(s)], &l.rest[thigh(s)]);
            (k < 1.0).then(|| (k, t, inv(&t), (a + b) / 2.0))
        });
        let hip_in = |p: P, q: P, sd: Option<usize>| -> P {
            let s = sd.unwrap_or(usize::from(q[0] >= rig.cx()));
            let Some((k, t, back, x)) = &hips[s] else { return p };
            let v = ap(back, p);
            if (v[0] - x) * way(s) <= 0.0 { return p }
            ap(t, [x + (v[0] - x) * (1.0 + (k - 1.0) * ((q[1] - y0) / (y1 - y0)).clamp(0.0, 1.0)), v[1]])
        };
        let go = |q: P, s: Option<usize>| hip_in(mv.go(q, s, None), q, s);
        let top = if mv.all { ALL } else { l.crotch - PELVIS_BAND };
        let moved_by = |raw: &Markup, top: f64, s: Option<usize>| -> Nodes { raw.cut(top, FINE, false).iter().map(|c| moved(c, &|q| go(q, s))).collect() };
        let Some(stripe) = StripeMove::of(rig.cx(), l, &PelvisMove::of(rig, &self.w, l, true)) else { return moved_by(&l.pelvis_raw, top, None) };
        let mut base = moved_by(&l.pelvis_base, top, None);
        let lay = |q: P, s: Option<usize>, band: bool| hip_in(stripe.lay(q, s, band), q, s);
        let mut pat = laid(l, &l.pelvis_pat, &lay, None, &|_| true);
        pat.extend(self.gore(l, &lay, &|q| go(q, None)));
        let clear = l.pelvis_pat.clear() || l.pat_clear();
        let shown: Vec<usize> = (0..2).filter(|s| self.lift(l, *s) < THIGH_IN[1]).collect();
        let under = |keep: &dyn Fn(&[f64; 4]) -> bool| -> Nodes { shown.iter().flat_map(|s| laid(l, &l.pat[thigh(*s)], &lay, Some(*s), keep)).collect() };
        if clear {
            let past = |band: bool| Clip::without(&l.pelvis_base.cut(ALL, FINE, false).iter().flat_map(|c| &c.rings).map(|r| r.pts.iter().map(|q| lay(*q, None, band)).collect()).collect::<Vec<_>>());
            let mut all = vec![clipped(past(false), under(&|b| !l.across_band(b))), clipped(past(true), under(&|b| l.across_band(b)))];
            all.extend(pat);
            let over = patterned(all, &base);
            base.extend(over);
            return base;
        }
        let wide: Vec<_> = [[0.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [1.0, 0.0]].iter().flat_map(|[x, y]| shapes(&base, &tr(x * PAST_EDGE, y * PAST_EDGE)).collect::<Vec<_>>()).collect();
        let mut all = vec![];
        let under = under(&|_| true);
        if !under.is_empty() { all.push(clipped(clip_of(wide), under)) }
        all.extend(pat);
        let on: Nodes = base.iter().cloned().chain((0..2).flat_map(|s| moved_by(&l.raw_base[thigh(s)], ALL, Some(s)))).collect();
        base.extend(patterned(all, &on));
        base
    }
    /// goreOf: stripes down both sides of the hips, met in the middle
    fn gore(&self, l: &Leg, lay: &Lay, go: &dyn Fn(P) -> P) -> Nodes {
        if l.stripes_down() < 3 { return vec![] }
        let (cx, yc) = (self.cx(), l.crotch);
        let past = |q: P, a: Option<usize>, b: bool| lay(if q[1] > yc - 0.6 { [q[0], q[1] + 4.0] } else { q }, a, b);
        let mid: Vec<P> = (0..=40).map(|i| go([cx, yc - 14.0 + i as f64 / 2.0])).collect();
        (0..2).map(|s| {
            let (far, last) = (200.0 * way(s), mid[mid.len() - 1]);
            let ring: Vec<P> = mid.iter().copied().chain([[last[0] + far, last[1]], [mid[0][0] + far, mid[0][1]]]).collect();
            // (the other side's long stripes, laid as this side's)
            clipped(Clip::of(poly(&ring)), laid(l, &l.pelvis_pat, &past, Some(s), &|b| b[3] - b[1] > 11.5 && (b[0] + b[2] < 2.0 * cx) == (s == 1)))
        }).collect()
    }

    /// skirtOver
    fn skirt(&self, over: Option<&[Vec<P>; 2]>) -> Nodes {
        let Some(legs) = self.legs() else { return vec![] };
        SkirtShape::of(&self.k.rig, &self.w, &legs.bottom, Some(&legs.skin), over).drawn()
    }
    fn hand_behind(&self, b: usize) -> bool {
        let Some(h) = self.hem() else { return false };
        let [x, y] = ap(&inv(&self.w[TORSO]), ap(&self.w[b], [if b == fore(0) { 40.0 } else { 160.0 }, 149.0]));
        y <= (h.hem + 3.0 + HAND_R).min(if self.tucked_into().is_some() { f64::INFINITY } else { HAND_LOW }) && x >= side_at(&h.profiles[0], h.hem) - HAND_R && x <= side_at(&h.profiles[1], h.hem) + HAND_R
    }
    /// tuckSides: the top's sides from a skirt's waist down, and a little wider all round
    fn tuck_sides(&self, into: &Leg) -> Option<([Vec<P>; 2], Vec<P>)> {
        let (h, waist) = (self.hem()?, into.skirt_rows().0[0].first()?.0 as f64);
        let belly = if h.hem < waist + 2.0 { 0.3 } else { 0.0 };
        let (mut sides, mut l, mut r): ([Vec<P>; 2], Vec<P>, Vec<P>) = Default::default();
        let mut y = waist - 2.0;
        while y <= h.hem + 3.0 {
            let at = [y.min(h.hem), y.min(h.hem - TUCK_ROUND)];
            let x0 = at.iter().map(|v| side_at(&h.profiles[0], *v) - belly).fold(f64::INFINITY, f64::min);
            let x1 = at.iter().map(|v| side_at(&h.profiles[1], *v) + belly).fold(f64::NEG_INFINITY, f64::max);
            (l.push(self.go([x0 - TUCK_EDGE, y])), r.push(self.go([x1 + TUCK_EDGE, y])));
            (sides[0].push(self.go([x0, y])), sides[1].push(self.go([x1, y])));
            y += 1.0;
        }
        l.extend(r.into_iter().rev());
        (!sides[0].is_empty()).then_some((sides, l))
    }
    fn tucked(&mut self) -> Nodes {
        let Some((sides, ring)) = self.tucked_into().and_then(|l| self.tuck_sides(l)) else { return vec![] };
        let mut clip = vec![(poly(&ring), ID, false)];
        for (b, x, d) in [(4, 40.0, 1.0), (6, 160.0, -1.0)] {
            if self.hand_behind(b) { clip.push((poly(&[[x - d * 20.0, 135.0], [x + d * 26.0, 135.0], [x + d * 26.0, 163.0], [x - d * 20.0, 163.0]]), self.w[b], false)) }
        }
        vec![group(Group { opacity: 0.999, clip: Some(ClipRef::Here(called("tuck-", clip_of(clip)))), kids: self.at(PELVIS, self.skirt(Some(&sides))), ..Group::default() })]
    }

    // ------------------------------------------------------------ the feet
    fn under_hem(&self, nodes: Nodes) -> Nodes {
        let Some(l) = self.legs().filter(|l| l.bottom.skirt) else { return nodes };
        let y = l.bottom.skirt_hem - 1.0;
        let Some([dir, _]) = self.shoe.and_then(|k| k.toe[0].or(k.toe[1])) else { return without(&[self.over_hip(&l.bottom, y)], nodes) };
        // (a toe out past the hem's end may curl up beside it, setup016's)
        let ([h0, h1], up, m) = (hem_span(&l.bottom.bone[PELVIS], y - 1.0), y - TOE_UP, mul(&self.w[PELVIS], &l.bottom.rest[PELVIS]));
        let (x0, x1) = (if dir < 0.0 { h0 - TOE_OUT } else { -200.0 }, if dir > 0.0 { h1 + TOE_OUT } else { 400.0 });
        without(&[[[x0, y], [x1, y], [x1, up], [400.0, up], [400.0, y - 200.0], [-200.0, y - 200.0], [-200.0, up], [x0, up]].iter().map(|q| ap(&m, *q)).collect()], nodes)
    }
    fn hem_of(&self, s: usize) -> f64 { self.legs().and_then(|l| l.bottom.hem[s]).unwrap_or(-1000.0) }
    fn boot_over(&self, s: usize, it: &Shoe) -> bool {
        it.boot.is_some_and(|b| self.legs().is_some() && self.hem_of(s) + HEM_LOW <= it.boot_r.filter(|_| s == 1).unwrap_or(b) + if it.fill.is_some() { 0.0 } else { 1.0 })
    }
    fn hem_span(&self, s: usize, y: f64) -> P { hem_span(match self.legs() { Some(l) => &l.bottom.bone[calf(s)], None => &self.k.sample_calf[s] }, y) }
    fn shoe_out(&self, s: usize, span: P, hem: f64) -> f64 {
        let dir = self.shoe.and_then(|k| k.toe[s]).map(|t| t[0]);
        if hem < LONG_HEM && !(dir.is_some() && self.shoe.is_some_and(|k| k.fill.is_none() && k.boot.is_some_and(|b| b < BOOT_TOP))) { return 0.0 }
        let [x0, x1] = self.hem_span(s, hem - HEM_CORNER);
        let go = if hem < LONG_HEM { 0.0 } else { (x0 + x1 - span[0] - span[1]) / 2.0 + way(s) * SHOE_LEAN };
        let Some(dir) = dir else { return go };
        // (turned to the side: its heel no more than HEEL_IN in from the hem's back)
        let back = if dir > 0.0 { x0 } else { x1 } + dir * HEEL_IN - (ANKLE[s] - dir * HEEL);
        if dir > 0.0 { go.min(back) } else { go.max(back) }
    }
    fn shoe_over(&self, s: usize, hem: f64, it: &Shoe) -> Nodes {
        self.at(calf(s), vec![at(&tr(self.shoe_out(s, it.span[s], hem), 0.0), it.bare[s].clone())])
    }
    fn boot_under(&self, s: usize, hem: f64, it: &Shoe, kids: Nodes) -> Nodes {
        let ([x0, x1], go) = (self.hem_span(s, hem - HEM_CORNER), self.shoe_out(s, it.span[s], hem));
        let [s0, s1] = it.span[s].map(|x| x + go);
        let end = |x: f64, out: f64| { let w = out - x; let h = (w.abs() * 1.5).min(4.5); [[x, hem], [x + w * 0.55, hem], [out, hem + h * 0.45], [out, hem + h]] };
        // (a toe out to the side: its top from the hem's end round down to its own tip)
        let toe = it.toe[s].map(|[dir, tip]| (dir, tip + go));
        let r = match toe { Some((dir, tip)) if dir > 0.0 => end(x1, tip.max(x1 + 1.0)), _ => end(x1.min(s1), s1) };
        let l = match toe { Some((dir, tip)) if dir < 0.0 => end(x0, tip.min(x0 - 1.0)), _ => end(x0.max(s0), s0) };
        let d = vec![Seg::M(l[0]), Seg::L(r[0]), Seg::C(r[1], r[2], r[3]), Seg::L([1000.0, r[3][1]]), Seg::L([1000.0, 1000.0]), Seg::L([-1000.0, 1000.0]), Seg::L([-1000.0, l[3][1]]), Seg::L(l[3]), Seg::C(l[2], l[1], l[0]), Seg::Z];
        self.at(calf(s), vec![clipped(called(["boot-L-", "boot-R-"][s], Clip::of(Arc::new(d))), vec![at(&tr(go, 0.0), kids)])])
    }
    /// a sock that bends with the leg
    fn sock_bends(&self, s: usize) -> bool {
        match (&self.o.socks, self.legs()) { (Some(k), Some(l)) => k.bend.is_some() && !l.bottom.no_skin && self.boot_over(s, k) && self.lift(&l.skin, s) <= KNEE_LIFT, _ => false }
    }
    fn sock_at(&self, s: usize) -> Nodes {
        let (Some(bend), Some(l)) = (self.o.socks.as_ref().and_then(|k| k.bend.as_ref()), self.legs()) else { return vec![] };
        let Some(ring) = SockRing::of(&self.k.rig, &self.w, &l.skin, self.skin(), s) else { return vec![] };
        self.o.told(["data-sock=\"L\"", "data-sock=\"R\""][s], self.o.owned("sock", bend[s].cut(ALL, FINE, false).iter().map(|c| moved(c, &|q| ring.lay(q))).collect()))
    }
    /// sockLeg: a sock under a shoe
    fn sock_leg(&self, s: usize, hem: f64, sock: &Shoe) -> Nodes {
        let Some(l) = self.legs() else { return vec![] };
        let low = self.shoe.filter(|k| k.toe[s].is_some()).map_or(SOCK_IN, |k| k.join);
        let cut = |m: M, kids: Nodes| vec![clipped(called("sock-", clip_of(vec![(poly(&[[-1000.0, -1000.0], [1000.0, -1000.0], [1000.0, low], [-1000.0, low]]), m, false)])), kids)];
        if self.sock_bends(s) { return self.under_hem(cut(mul(&self.w[calf(s)], &l.skin.rest[calf(s)]), self.sock_at(s))) }
        let own = cut(ID, sock.sides[s].clone());
        if self.boot_over(s, sock) { self.under_hem(self.at(calf(s), own)) } else { self.boot_under(s, hem + HEM_LOW, sock, own) }
    }
    /// skinLeg: the bare leg under the trousers' hem, a long sock on it
    fn skin_leg(&mut self, b: usize, bare: f64) -> Nodes { let leg = self.bare_leg(b, bare); self.o.owned("legs", leg) }
    fn bare_leg(&mut self, b: usize, bare: f64) -> Nodes {
        let (s, o) = (side_of(b), self.o);
        let (Some(l), Some((k, up))) = (self.legs(), o.socks.as_ref().filter(|_| bare < LONG_HEM).and_then(|k| Some((k, k.up.as_ref()?)))) else { return self.leg_layer(true, b, Some(bare), None) };
        let paint = |c: &Arc<str>| Paint { fill: Some(c.clone()), name: k.named(c), stroke: Some(c.clone()), width: Some(SOCK_OVER), ..Paint::default() };
        if self.lift(&l.skin, s) > KNEE_LIFT {
            let mut out = self.leg_layer(true, b, Some(bare), None);
            for (y, c) in up {
                if is_thigh(b) && *y > l.skin.knee_y[s].unwrap_or(1e9) { continue }
                let leg = self.leg_layer(true, b, Some(bare.max(*y)), Some(*y > bare));
                let sock = each_path(&leg, &mut |p| vec![Node::Path(if p.paint.skin() { Path { paint: Paint { fill_opacity: p.paint.fill_opacity, opacity: p.paint.opacity, ..paint(c) }, ..p.clone() } } else { p.clone() })]);
                out.extend(o.owned("sock", sock));
            }
            return out;
        }
        if is_calf(b) { return vec![] }
        let (top, mut out) = (up[0].0, vec![]);
        let from = top.max(bare - SOCK_UNDER);
        if top > bare {
            let leg = self.leg_layer(true, b, Some(bare), None);
            if let Some(ring) = SockRing::of(&self.k.rig, &self.w, &l.skin, self.skin(), s) { out.push(clipped(Clip::of(ring.ring(0.0, top + SOCK_SKIN, 3.0)), leg)) }
        }
        if let Some(ring) = SockRing::of(&self.k.rig, &self.w, &l.skin, self.skin(), s) {
            for (i, (y, c)) in up.iter().enumerate() {
                if up.get(i + 1).is_none_or(|n| n.0 > from) { out.extend(o.owned("sock", vec![Node::Path(Path::new(ring.ring(y.max(from), k.boot.unwrap_or(0.0) + 1.0, 0.0), paint(c)))])) }
            }
        }
        out
    }

    // ------------------------------------------------------------ a part of the sample's, as what is worn in its place
    fn part(&mut self, id: usize) -> Nodes {
        let Some(b) = self.k.rig.elements[id].bone else { return self.part_of(id) };
        let pos = |i: Option<usize>| i.and_then(|i| self.st.order.iter().position(|o| *o == i));
        let (i, last) = (pos(Some(id)), pos(self.last_pants));
        let Some(l) = self.legs().map(|l| &l.bottom) else { return self.part_of(id) };
        if self.hem().is_some() && (if l.skirt { self.tucked_into().is_none() } else { l.sides.is_some() }) && !self.in_front && !self.done.contains(&("torso", 0)) && is_fore(b) && i > last && self.hand_behind(b) {
            let (cx, sides) = (self.cx(), if l.skirt { &l.skirt_rows().0 } else { &l.sides.as_ref().expect("with sides").out });
            let shape = l.skirt.then(|| (mul(&self.w[PELVIS], &l.rest[PELVIS]), SkirtShape::of(&self.k.rig, &self.w, l, self.legs().map(|l| &l.skin), None)));
            let go = |q: P, s: usize| match &shape { Some((m, shape)) => ap(m, shape.at(q)), None => self.bottom().go(q, Some(s), None) };
            let low = if l.skirt { l.skirt_hem + 9.0 } else { l.crotch + 18.0 };
            let row = |s: usize| sides[s].iter().filter(|r| (r.0 as f64) < low).map(|(y, x)| go([cx + way(s) * x, *y as f64], s)).collect::<Vec<P>>();
            let ring = row(0).into_iter().chain(row(1).into_iter().rev()).collect();
            return without(&[ring], self.part_of(id));
        }
        if l.skirt || l.crotch == 0.0 || !(is_upper(b) || is_fore(b)) || i.is_none() || i > last { return self.part_of(id) }
        let (m, x, y) = (mul(&self.w[PELVIS], &l.rest[PELVIS]), self.cx(), l.crotch);
        let gap = [[x - 6.0, y - 4.0], [x + 6.0, y - 4.0], [x + 6.0, y + 16.0], [x - 6.0, y + 16.0]].iter().map(|q| ap(&m, *q)).collect();
        without(&[gap], self.part_of(id))
    }

    /// a part of the sample's own as drawn; for the page, by its name
    fn own_id(&self, id: usize) -> Nodes {
        let el = &self.k.rig.elements[id];
        self.o.told(&format!("id=\"{}\"", el.id), el.nodes.clone())
    }
    /// dressed (page.html): a part with what is carried on it, marked for the page where it is drawn after the other arm
    /// (late) or over its own forearm (upper)
    fn dressed(&mut self, id: usize, order: &[usize]) -> Nodes {
        let out = self.clothed(id, order);
        if self.o.page != Some(true) { return out }
        let bone = |i: &usize| self.k.rig.elements[*i].bone;
        let Some(b) = bone(&id) else { return out };
        if order.iter().rev().find_map(|i| bone(i).filter(|b| is_fore(*b))) == Some(b) { return self.o.owned("late", out) }
        let at = |f: &dyn Fn(&usize) -> bool| order.iter().position(f);
        let upper_last = is_upper(b) && at(&|i| bone(i) == Some(fore(side_of(b)))).is_some_and(|f| at(&|i| *i == id).is_some_and(|i| f < i));
        if upper_last { self.o.owned("upper", out) } else { out }
    }
    /// A part, with the marks of what is carried on its bone.
    fn clothed(&mut self, id: usize, order: &[usize]) -> Nodes {
        let bone_of = |i: &&usize| self.k.rig.elements[**i].bone;
        let on = match bone_of(&&id) { Some(TORSO) => ON_TORSO, Some(b) if is_fore(b) => IN_HAND[side_of(b)], _ => return self.part(id) };
        // (its copy in front all in: what the hand holds is there alone, a see-through ring showed twice as deep)
        if !self.in_front && [&self.st.front, &self.st.raised].into_iter().flatten().any(|c| c.1 >= 1.0 && bone_of(&&id).is_some_and(|b| c.0.contains(&b))) { return self.part(id) }
        let same = |i: &&usize| bone_of(i) == bone_of(&&id);
        let first = on != ON_TORSO && order.iter().find(same) == Some(&id);
        let last = order.iter().rfind(same) == Some(&id);
        let last_fore = order.iter().rfind(|i| bone_of(i).is_some_and(is_fore)) == Some(&id);
        let mut out = vec![];
        if first { out.push(item(on, false)) }
        out.extend(self.part(id));
        if last { out.push(item(on, true)) }
        if last_fore { out.push(item(IN_BOTH, true)) }
        out
    }
    fn part_of(&mut self, id: usize) -> Nodes {
        let el = &self.k.rig.elements[id];
        let Some(b) = el.bone else { return self.own_id(id) };
        let s = side_of(b);
        if is_fore(b) && self.hem().is_some() && !self.in_front && self.done.contains(&("torso", 0)) && self.done.contains(&("skinUpper", s)) && self.done.insert(("over", s)) {
            let mut out = self.upper_over(s);
            out.extend(self.part_of(id));
            return out;
        }
        let shoe = self.shoe;
        if el.role == Role::Pants { if let Some(legs) = self.legs() { return self.pants(id, b, legs) } }
        if let Some(shoe) = shoe.filter(|_| el.role == Role::Shoe) {
            if self.done.contains(&("shoe", s)) || (shoe.boot.is_some() && self.legs().is_some()) { return vec![] }
            self.done.insert(("shoe", s));
            return if shoe.over { vec![] } else if shoe.boot.is_some() { self.boot_under(s, TROUSERS_HEM, shoe, shoe.sides[s].clone()) } else { self.at(b, shoe.sides[s].clone()) };
        }
        if self.top.is_some() && el.role == Role::Shirt { return self.shirt(b) }
        let mut out = if el.role == Role::Hand { self.hand_line(b) } else { vec![] };
        if let Some(to) = self.placed().and_then(|v| v.skin_to[s]).filter(|_| el.role == Role::Hand) {
            let k = &self.k.arms[s];
            let mut d = k.band(k.half - SKIN_IN, -60.0, to);
            d.extend(k.band(60.0, to - 0.01, 120.0));
            out.extend(self.at(b, vec![clipped(called("arm-fore", Clip::of(Arc::new(d))), self.own_id(id))]));
            return out;
        }
        if el.role == Role::Shoe {
            if let Some(hem) = self.legs().and_then(|l| l.bottom.hem[s]).filter(|h| *h != 0.0) {
                return self.at(b, vec![at(&tr(self.shoe_out(s, self.k.sample_span[s], hem + HEM_LOW), 0.0), self.own_id(id))]);
            }
        }
        out.extend(self.at(b, self.own_id(id)));
        if let Some(shoe) = shoe.filter(|k| self.legs().is_none() && k.over && id == self.k.rig.sample_calf[s]) { out.extend(self.shoe_over(s, TROUSERS_HEM, shoe)) }
        out
    }

    /// handLine: a bare forearm or hand (or a glove alone, with no line of its own) over the other's, drawn before it:
    /// the same line as a sleeve's in front
    fn hand_line(&mut self, b: usize) -> Nodes {
        let (s, o) = (side_of(b), 1 - side_of(b));
        self.done.insert(("hand", s));
        if !self.done.contains(&("hand", o)) { return vec![] }
        let worn = |s: usize| {
            let skin = self.k.rig.elements.iter().find(|e| e.role == Role::Hand && e.bone == Some(fore(s))).map_or(&[][..], |e| &e.nodes);
            let glove = if self.placed().is_some_and(|v| v.line[fore(s)].is_empty()) { self.sleeve(fore(s)) } else { &[] };
            skin.iter().chain(glove).cloned().collect::<Nodes>()
        };
        let mut line = vec![];
        all_paths(&worn(s), &ID, &mut |p, m| line.push(Node::Path(Path { m: *m, paint: black(2.0 * BEHIND_LINE, 0.15), ..p.clone() })));
        vec![clipped(called("hand-", clip_of(shapes(&worn(o), &self.w[fore(o)]).collect())), self.at(b, line))]
    }

    fn pants(&mut self, id: usize, b: usize, legs: &'a Legs) -> Nodes {
        let (s, l, o) = (side_of(b), &legs.bottom, self.o);
        let (mut out, on_leg) = (vec![], b != PELVIS);
        let hem = if on_leg { self.hem_of(s) } else { -1000.0 };
        let bare = if l.no_skin { 1000.0 } else { hem };
        let lifted = on_leg && self.lift(&legs.skin, s) > KNEE_LIFT;
        if on_leg && self.done.insert(("skin", s)) {
            if !lifted && l.skirt && l.skirt_hem < THIGH_TOP + 2.0 {
                let [a, z] = hem_span(&legs.skin.bone[thigh(s)], THIGH_TOP + 1.0);
                let (x0, x1) = if s == 0 { (a + 0.8, z) } else { (a, z - 0.8) };
                let d = poly(&[[x0, THIGH_TOP - THIGH_UP], [x1, THIGH_TOP - THIGH_UP], [x1, THIGH_TOP + 1.0], [x0, THIGH_TOP + 1.0]]);
                out.push(Node::Path(Path { m: mul(&self.w[thigh(s)], &legs.skin.rest[thigh(s)]), ..Path::new(d, Paint::fill(SKIN)) }));
            }
            let leg = self.skin_leg(thigh(s), bare);
            out.extend(if lifted { self.under_hem(leg) } else { leg });
            if !lifted { self.done.insert(("skinCalf", s)); out.extend(self.skin_leg(calf(s), bare)) }
        }
        if is_calf(b) && self.done.insert(("skinCalf", s)) { let leg = self.skin_leg(b, bare); out.extend(if lifted { self.under_hem(leg) } else { leg }) }
        let boot = self.shoe.filter(|k| k.boot.is_some() && is_calf(b));
        let over = boot.is_some_and(|k| k.over && k.toe[s].is_none() && (l.no_skin || !self.boot_over(s, k)));
        let mut feet = match o.sock().filter(|_| is_calf(b)) { Some(k) => self.sock_leg(s, hem, k), None => vec![] };
        if let Some(k) = boot.filter(|k| !over && !self.boot_over(s, k)) { feet.extend(self.boot_under(s, hem + HEM_LOW, k, k.sides[s].clone())) }
        if l.no_skin { out.append(&mut feet) }
        if on_leg { let leg = self.leg_layer(false, b, None, None); out.extend(if is_thigh(b) { self.past(leg) } else { leg }) }
        out.append(&mut feet);
        if let Some(k) = boot {
            if over { out.extend(self.shoe_over(s, hem + HEM_LOW, k)) }
            else if let Some((foot, sock)) = k.sock_foot[s].as_ref().zip(o.socks.as_ref()).filter(|_| self.boot_over(s, k)) {
                // (a sock alone, turned: the leg's own down to the ankle, the foot under it)
                let own = if self.sock_bends(s) { self.sock_at(s) } else { self.at(b, sock.sides[s].clone()) };
                let mut on = vec![clipped(clip_of(vec![(poly(&[[-1000.0, -1000.0], [1000.0, -1000.0], [1000.0, k.join], [-1000.0, k.join]]), self.w[b], false)]), own)];
                on.extend(self.at(b, foot.clone()));
                out.extend(self.under_hem(on));
            } else if self.boot_over(s, k) { let on = if o.shoe_is_sock && self.sock_bends(s) { self.sock_at(s) } else { self.at(b, k.sides[s].clone()) }; out.extend(self.under_hem(on)) }
        }
        if Some(id) == self.last_pants {
            if l.skirt { self.done.insert(("skirt", 0)); }
            let kids = if !l.pelvis_raw.is_empty() { self.sit_waist(self.pelvis()) } else if l.skirt {
                let sides = self.tucked_into().and_then(|l| self.tuck_sides(l)).map(|t| t.0);
                self.at(PELVIS, self.skirt(sides.as_ref()))
            } else { self.at(PELVIS, l.bone[PELVIS].nodes()) };
            out.extend(self.past(vec![group(Group { what: Some("pelvis".into()), kids, ..Group::default() })]));
        }
        out
    }

    fn shirt(&mut self, b: usize) -> Nodes {
        let (s, w) = (side_of(b), self.w);
        let Some(v) = self.placed() else { return vec![] };
        let mut out = vec![];
        if is_upper(b) && self.done.insert(("skinUpper", s)) { out = self.o.told(["data-skin=\"upperL\"", "data-skin=\"upperR\""][s], self.skin_upper(s, self.top.as_ref().and_then(|t| t.1.skin_from[s]))) }
        if b == TORSO {
            if v.bone[TORSO].is_empty() || !self.done.insert(("torso", 0)) { return out }
            let whole = group(Group { what: Some(BONES[b].into()), kids: self.whole_torso().to_vec(), ..Group::default() });
            out.extend(without(&self.past_side(), vec![whole]));
            return out;
        }
        if self.sleeve(b).is_empty() || !self.done.insert(("sleeve", b)) { return out }
        let el = v.elbow[s].as_ref();
        let mut kids = vec![];
        if is_fore(b) && (self.in_front || self.done.contains(&("torso", 0))) && !v.line[b].is_empty() {
            let over = |name: &'static str, os: &[usize]| clipped(called(name, clip_of(os.iter().flat_map(|o| shapes(if *o == TORSO { &v.bone[TORSO] } else { self.sleeve(*o) }, &w[*o]).collect::<Vec<_>>()).collect())), self.at(b, v.line[b].clone()));
            kids.push(over(["over-foreL-", "over-foreR-"][s], &order_of(&[1, 3, 5, 4, 6], |o| *o != b && *o != upper(s))));
            let up = el.map_or(1.0, |el| ramp(fold_of(&w, el, b).bend, OWN_LINE_BEND));
            if up != 0.0 { kids.push(faded(up, vec![over(["over-foreL-own-", "over-foreR-own-"][s], &[upper(s)])])) }
        }
        let round = fillet(&self.k.rig, &w, el);
        let fill: Nodes = round.fill.iter().map(|d| Node::Path(Path::new(d.clone(), v.paint[s].clone()))).collect();
        let seamed = self.seamed(b);
        let mut half = self.at(b, seamed);
        if is_upper(b) { half.extend(self.hem_down(s)) }
        let met = self.top.as_ref().and_then(|t| t.1.met[b].clone());
        let other = self.done.contains(&("sleeve", if is_fore(b) { upper(s) } else { fore(s) }));
        if let (Some(met), Some(el)) = (met.filter(|_| other || (self.in_front && is_fore(b))), el) {
            let f = fold_of(&w, el, b);
            let k = if is_upper(b) { 1.0 } else { 1.0 - ramp(f.bend, FOLD_BEND) };
            let m = unit(std::array::from_fn(|i| f.n[i] * k - f.mine[i] * (1.0 - k)));
            let (u, off) = ([-m[1], m[0]], (1.0 - k) * FOLD_PAST);
            let q = |x: f64, y: f64| on(on(f.e, u, x), m, y + off);
            half = if k != 0.0 { self.at(b, self.top.as_ref().map_or(vec![], |t| t.1.cap[b].clone())) } else { vec![] };
            half.push(clipped(called(if is_upper(b) { "fold-upper-" } else { "fold-fore-" }, Clip::of(poly(&[q(-60.0, 0.0), q(60.0, 0.0), q(60.0, -90.0), q(-60.0, -90.0)]))), fill.iter().cloned().chain(self.at(b, met)).collect()));
        }
        if !round.trim.is_empty() {
            let mut d = path("M-1000 -1000H2000V2000H-1000Z").unwrap_or_default();
            d.extend(round.trim);
            half = vec![clipped(clip_of(vec![(Arc::new(d), ID, true)]), half)];
        }
        kids.extend(self.at(b, v.anchor[b].clone()));
        kids.extend(fill);
        kids.extend(half);
        kids.extend(self.behind_line(b));
        if let Some((hole, _)) = self.top.as_ref().and_then(|t| t.0.neck.as_ref()).filter(|_| is_upper(b)) {
            let mut d = path("M-1000 -1000H2000V2000H-1000Z").unwrap_or_default();
            d.extend(hole.iter());
            kids = vec![clipped(clip_of(vec![(Arc::new(d), w[TORSO], true)]), kids)];
        }
        out.push(group(Group { what: Some(BONES[b].into()), kids, ..Group::default() }));
        out
    }

    /// armEdge: an upper arm's edge over the body, from the armpit to the elbow, and where its line starts
    fn arm_edge(&self, s: usize) -> Option<(P, P, Option<P>)> {
        let (top, w) = (self.o.top.as_ref()?, &self.w);
        let (d, cx, into, v) = (way(s), self.cx(), inv(&w[TORSO]), &top.placed);
        let [a, e] = [upper(s), fore(s)].map(|o| ap(&into, ap(&w[o], self.k.rig.pivots[o])));
        let l = hyp(a, e);
        let y0 = top.shoulder[s][1];
        // (from the outermost piece there, where the torso as it bends has it)
        let far = if top.edge[s].abs() < 1e3 { (top.edge[s] - cx) * d } else { 0.0 }; // (none of it that high: top033)
        let p = [cx + d * top.reach[s].at(y0).max(far), y0];
        let p = self.mv.as_ref().map_or(p, |m| ap(&into, m.go(p)));
        let q = on(e, [(e[1] - a[1]) / l, (a[0] - e[0]) / l], -d * ARM_HALF);
        if q[1] <= p[1] || (q[0] - cx) * d > top.reach[s].at(q[1]) { return None }
        // (by a side line of the drawing's own, the arm's edge only from where it covers that)
        let from = match &top.own_line {
            None => Some(p),
            Some(own) => {
                let [a, b] = own[s].map(|x| self.mv.as_ref().map_or(x, |m| ap(&into, m.go(x))));
                let [u, v] = [p, q].map(|x| (x[0] - a[0] - (b[0] - a[0]) * (x[1] - a[1]) / (b[1] - a[1])) * d);
                if v >= 0.0 { None } else if u > 0.0 { Some(on(p, sub(q, p), u / (u - v))) } else { Some(p) }
            }
        };
        Some((p, q, from.filter(|_| !self.sleeve(upper(s)).is_empty() && !v.line[fore(s)].is_empty() && !v.apart)))
    }

    /// upperOver: an upper arm drawn again over the body, outside its side
    fn upper_over(&mut self, s: usize) -> Nodes {
        let (Some(top), w) = (self.o.top.as_ref(), self.w) else { return vec![] };
        let (d, cx, v) = (way(s), self.cx(), &top.placed);
        let Some((p, q, from)) = self.arm_edge(s) else { return vec![] };
        self.done.remove(&("sleeve", upper(s)));
        self.done.remove(&("skinUpper", s));
        let ring = [[cx + d * 200.0, p[1]], p, q, [q[0], 400.0], [cx + d * 200.0, 400.0]].map(|x| ap(&w[TORSO], x));
        let kids = order_of(&self.st.order, |i| self.k.rig.elements[*i].bone == Some(upper(s))).into_iter().flat_map(|i| self.part_of(i)).collect();
        let name = ["upper-L-", "upper-R-"][s];
        let mut out = vec![clipped(called(name, Clip::of(poly(&ring))), kids)];
        if let Some(from) = from {
            let line = drawn([from, q].iter().enumerate().map(|(i, x)| { let x = ap(&w[TORSO], *x); if i == 0 { Seg::M(x) } else { Seg::L(x) } }).collect(), black(BEHIND_LINE, v.behind));
            out.push(clipped(called(name, clip_of(shapes(self.sleeve(upper(s)), &w[upper(s)]).collect())), vec![line]));
        }
        out
    }

    /// specialSvg: an item over the whole body
    fn special(&self) -> Nodes {
        let Some(sp) = &self.o.special else { return vec![] };
        let rig = &self.k.rig;
        let feet = |w: &Worlds| [8, 10].map(|b| ap(&w[b], [rig.pivots[b][0], sp.foot]));
        let (now, was, neck) = (feet(&self.w), feet(&rig.rest_w), [100.0, rig.pivots[HEAD][1]]);
        let b = [100.0 + (now[0][0] + now[1][0] - was[0][0] - was[1][0]) / 2.0, sp.foot + (now[0][1] - was[0][1]).max(now[1][1] - was[1][1]).min(0.0)];
        let v = sub(ap(&mul(&self.w[TORSO], &inv(&rig.rest_w[TORSO])), neck), b);
        let (lean, k) = (v[0].atan2(-v[1]).to_degrees(), v[0].hypot(v[1]) / (sp.foot - neck[1]));
        let m = mul(&tr(b[0], b[1]), &mul(&rot_at(lean, [0.0; 2]), &mul(&[1.0, 0.0, 0.0, k, 0.0, 0.0], &tr(-100.0, -sp.foot))));
        let t = self.st.studio.map_or(0.0, |t| (t * 30.0 / TAIL[2] * std::f64::consts::TAU).sin() * TAIL[0]);
        [(tr(b[0] - 100.0, b[1] - sp.foot), &sp.feet), (mul(&m, &rot_at(t - lean * TAIL[1], sp.pivot)), &sp.tail), (m, &sp.body)].into_iter()
            .filter(|(_, kids)| !kids.is_empty()).map(|(m, kids)| at(&m, kids.clone())).collect()
    }
}

/// hemSpan: a drawing across at a height
pub fn hem_span(m: &Markup, y: f64) -> P {
    let mut out = [f64::INFINITY, f64::NEG_INFINITY];
    for r in m.cut(ALL, 0.5, true).iter().flat_map(|c| &c.rings) { for (i, a) in r.pts.iter().enumerate() {
        let b = r.pts[(i + 1) % r.pts.len()];
        if (a[1] - y) * (b[1] - y) <= 0.0 && a[1] != b[1] { let x = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); out = [out[0].min(x), out[1].max(x)] }
    } }
    if out[0].is_finite() { out } else { [-1e3, 1e3] }
}

type Lay<'a> = dyn Fn(P, Option<usize>, bool) -> P + 'a;
/// laid: a pattern's rings (those kept) put by `lay`
fn laid(l: &Leg, raw: &Markup, lay: &Lay, sd: Option<usize>, keep: &dyn Fn(&[f64; 4]) -> bool) -> Nodes {
    raw.cut(ALL, FINE, false).iter().filter_map(|c| {
        let mut d = Vec::new();
        for r in &c.rings {
            let span = bounds(r.pts.iter().copied());
            if !keep(&span) { continue }
            let (side, band) = (sd.or(c.tag.side).or_else(|| over_middle(l.cx(), &span)), l.across_band(&span));
            thinned(r.pts.iter().map(|q| lay(*q, side, band)), &mut d);
        }
        (!d.is_empty()).then(|| drawn(d, c.paint.clone()))
    }).collect()
}
fn over_middle(cx: f64, [x0, _, x1, _]: &[f64; 4]) -> Option<usize> {
    let (l, o) = (cx - x0, x1 - cx);
    (l.min(o) > 0.05 && l.min(o) <= 1.0 && l.max(o) >= 4.0).then_some(usize::from(l <= o))
}
/// patterned: a pattern only on what is drawn under it
fn patterned(pattern: Nodes, on: &[Node]) -> Nodes { if pattern.is_empty() { pattern } else { vec![clipped(clip_of(shapes(on, &ID).collect()), pattern)] } }
