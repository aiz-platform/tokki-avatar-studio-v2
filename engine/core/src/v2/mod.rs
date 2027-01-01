//! The clothes of parts v2 bent by the engine itself, as those of v1 are: the kit (the skeleton, its motions, the body's own
//! skin: one file for all) and an item's drawing (a file each), as tools/pose_rig_lab/v2_kit.js writes them. The studio's
//! page (tools/pose_rig_lab/page.html) draws by this too: docs/parts-v2.md 「엔진이 직접 그리기」.
mod bend;
#[cfg(any(test, feature = "check"))]
pub mod check;
#[cfg(any(test, feature = "check"))]
mod check_bare;
mod draw;
mod effects;
mod flat;
mod item;
mod rig;
mod svg;
mod write;

pub use effects::{Effects, Goes};
use crate::EngineError;
use item::*;
use rig::*;
use serde::Deserialize;
use std::collections::HashMap;
use std::sync::Arc;
use svg::*;

/// The version of the kit and the items this engine reads.
pub const V2_FORMAT: u32 = 1;
/// A dress whose hem is this low is a long one: its legs barely move.
const DRESS_LONG: f64 = 210.0;
/// The most frames an item going round by itself may have.
const LOOP_MOST: usize = 1800;
/// The height of the sample shoe's top.
const SAMPLE_BOOT: f64 = 226.2;

#[derive(Deserialize)]
struct KitFile { format: String, version: u32, fps: f64, #[serde(default, rename = "gripLeft")] grip_left: Vec<String>, #[serde(default)] waist: Option<Waist>, #[serde(default)] feet: FeetJson, #[serde(flatten)] rig: RigFile, body: TopJson, legs: HashMap<String, LegsJson> }
#[derive(Deserialize)]
struct ItemFile { format: String, version: u32, id: String, parts: Parts }
#[derive(Deserialize, Default)]
struct Parts { top: Option<TopJson>, bottom: Option<BottomJson>, shoes: Option<ShoeJson>, socks: Option<ShoeJson>, special: Option<SpecialJson>, /** the sample's shoes over the socks (the page's 샘플 신발) */ #[serde(default, rename = "sampleShoes")] sample_shoes: bool }
#[derive(Deserialize)]
struct BottomJson { #[serde(flatten)] legs: LegsJson, /** which of the kit's bare legs are under it */ #[serde(default)] skin: String }
#[derive(Deserialize)]
struct ShoeJson {
    #[serde(rename = "L")] l: String, #[serde(rename = "R")] r: String, boot: Option<f64>, #[serde(rename = "bootR")] boot_r: Option<f64>, #[serde(default)] over: bool, fill: Option<String>,
    up: Option<Vec<(f64, String)>>, bend: Option<HashMap<String, String>>, side: Option<SideJson>,
    /// what of a sock an app changes the colour of, and its name (the page's; Paint::name)
    colour: Option<(String, String)>,
}
/// A shoe or a sock from the side (tools/pose_rig_lab/feet_side.py): laid on the left leg, its toe to the left.
#[derive(Deserialize)]
struct SideJson { m: String, tip: f64, neck: Option<f64>, #[serde(default)] shows: usize, join: Option<f64>, #[serde(default)] foot: String, #[serde(default)] under: Vec<String> }
/// What a turned foot is without an item's own: the bare foot (in a shoe that shows some of it, all of it), the sample's shoe.
#[derive(Deserialize, Default)]
struct FeetJson { #[serde(default)] skin: Vec<String>, sample: Option<SideJson> }
#[derive(Deserialize)]
struct SpecialJson { feet: String, tail: String, body: String, foot: f64, #[serde(default)] over: bool, pivot: Option<P>, #[serde(rename = "loop")] round: Option<LoopJson> }
#[derive(Deserialize)]
struct LoopJson { frames: usize, back: Vec<LoopPiece>, front: Vec<LoopPiece> }
/// markup (one, or one a frame), where it is put and how much of it shows at each frame
#[derive(Deserialize)]
struct LoopPiece { svg: Markups, m: Option<Vec<M>>, o: Option<Vec<f64>> }
#[derive(Deserialize)]
#[serde(untagged)]
enum Markups { One(String), Each(Vec<String>) }

/// What every outfit of parts v2 is put on.
pub struct Kit { rig: Rig, waist: Option<Waist>, arms: [Arm; 2], joints: [Joints; 2], skin: Placed, legs: HashMap<String, LegsJson>, sample_calf: [Markup; 2], sample_span: [P; 2], /** the sample's shoes as an item, for a turned foot */ sample_feet: Shoe, side_skin: Vec<Nodes>, sample_ring: Vec<P>, pub(crate) fps: f64, /** what both hands hold that is open where the left one is */ pub(crate) grip_left: Vec<String> }

struct Legs { bottom: Leg, skin: Leg }
#[derive(Clone)]
struct Shoe { sides: [Nodes; 2], /** without what is the foot's own skin */ bare: [Nodes; 2], span: [P; 2], boot: Option<f64>, boot_r: Option<f64>, over: bool, fill: Option<Arc<str>>, colour: Option<(Arc<str>, Arc<str>)>, up: Option<Vec<(f64, Arc<str>)>>, bend: Option<[Arc<Markup>; 2]>, side: Option<Arc<Side>>,
              /** a foot turned to the side (draw.rs turned_feet): the way its toe goes, how far; a sock's alone; where the leg's own sock ends */ toe: [Option<P>; 2], sock_foot: [Option<Nodes>; 2], join: f64 }
struct Side { m: Nodes, tip: f64, neck: f64, shows: usize, join: f64, foot: Nodes, under: Vec<Nodes> }
impl Side {
    fn of(j: &SideJson) -> Result<Arc<Side>, String> {
        let all = |v: &[String]| v.iter().map(|m| nodes_or_none(m)).collect::<Result<Vec<_>, _>>();
        Ok(Arc::new(Side { m: nodes_or_none(&j.m)?, tip: j.tip, neck: j.neck.unwrap_or(ANKLE_FRONT), shows: j.shows, join: j.join.unwrap_or(SIDE_JOIN), foot: nodes_or_none(&j.foot)?, under: all(&j.under)? }))
    }
}
/// A side's toe is what is out from here, but for one whose ankle is wider.
const ANKLE_FRONT: f64 = 82.3;
/// Where a sock on the leg ends and the turned foot begins, but for one whose pattern says another.
const SIDE_JOIN: f64 = 227.2;
struct Special { feet: Nodes, tail: Nodes, body: Nodes, foot: f64, over: bool, pivot: P, round: Option<Loop> }
/// An item its designer animated (tools/pose_rig_lab/spitem_loop.py): it goes round by itself, whatever the body does; what is
/// under the head and what is over it.
struct Loop { frames: usize, sides: [Vec<Turning>; 2] }
struct Turning { nodes: Vec<Nodes>, m: Option<Vec<M>>, o: Option<Vec<f64>>, /** its shapes, of one that never moves (the bowl: most of them) */ still: Option<Vec<Leaf>> }
fn flattened(n: &[Node]) -> Vec<Leaf> { flat::Flat::new(&HashMap::new()).shapes(n) }
impl Loop {
    fn of(j: &LoopJson) -> Result<Loop, String> {
        let n = j.frames;
        let turning = |p: &LoopPiece| -> Result<Turning, String> {
            let nodes = match &p.svg { Markups::One(s) => vec![nodes_or_none(s)?], Markups::Each(v) if v.len() == n => v.iter().map(|s| nodes_or_none(s)).collect::<Result<_, _>>()?, _ => return Err("a loop's drawings".into()) };
            if p.m.as_ref().is_some_and(|m| m.len() != n) || p.o.as_ref().is_some_and(|o| o.len() != n) { return Err("a loop's frames".into()) }
            let still = (nodes.len() == 1 && p.m.is_none() && p.o.is_none()).then(|| flattened(&special(nodes[0].clone())));
            Ok(Turning { nodes, m: p.m.clone(), o: p.o.clone(), still })
        };
        if !(1..=LOOP_MOST).contains(&n) { return Err("a loop's length".into()) }
        let side = |v: &[LoopPiece]| v.iter().map(turning).collect::<Result<Vec<_>, _>>();
        Ok(Loop { frames: n, sides: [side(&j.back)?, side(&j.front)?] })
    }
    fn shapes(&self, f: usize) -> [Vec<Leaf>; 2] {
        [0, 1].map(|i| self.sides[i].iter().flat_map(|p| p.still.clone().unwrap_or_else(|| flattened(&p.at(f)))).collect())
    }
}
impl Turning {
    fn at(&self, f: usize) -> Nodes {
        special(vec![group(Group { m: self.m.as_ref().map_or(ID, |m| m[f]), opacity: self.o.as_ref().map_or(1.0, |o| o[f]), kids: self.nodes[if self.nodes.len() > 1 { f } else { 0 }].clone(), ..Group::default() })])
    }
}
fn special(kids: Nodes) -> Nodes { vec![group(Group { what: Some("special".into()), kids, ..Group::default() })] }
/// The clothes put on.
struct Outfit { top: Option<Top>, legs: Option<Legs>, shoe: Option<Shoe>, shoe_is_sock: bool, socks: Option<Shoe>, special: Option<Special>, hold: Hold, hem_rest: bend::Rest, /** drawn for the page, and whether each piece says whose it is (the page's ownMarks) */ page: Option<bool> }
impl Outfit {
    /// ownedBy (page.html)
    fn owned(&self, whose: &str, kids: Nodes) -> Nodes { if self.page == Some(true) { marked(&format!("id=\"own-{whose}\""), kids) } else { kids } }
    /// marked for the page alone, where it is drawn (a clip made of the shapes takes none from within a group)
    fn told(&self, mark: &str, kids: Nodes) -> Nodes { if self.page.is_some() { marked(mark, kids) } else { kids } }
    fn sock(&self) -> Option<&Shoe> { self.socks.as_ref().filter(|_| !self.shoe_is_sock) }
}

fn angle(a: P, b: P) -> f64 { (b[1] - a[1]).atan2(b[0] - a[0]).to_degrees() }
/// A file as it is told, none of its numbers past what a drawing has (a broken one would ask for endless points).
fn told<T: serde::de::DeserializeOwned>(bytes: &[u8]) -> Result<T, EngineError> {
    fn sane(v: &serde_json::Value) -> bool {
        match v {
            serde_json::Value::Number(n) => n.as_f64().is_some_and(|n| n.abs() < 1e6),
            serde_json::Value::Array(a) => a.iter().all(sane),
            serde_json::Value::Object(o) => o.values().all(sane),
            _ => true,
        }
    }
    let v: serde_json::Value = serde_json::from_slice(bytes).map_err(|e| bad(&e.to_string()))?;
    if !sane(&v) { return Err(bad("a number out of range")) }
    serde_json::from_value(v).map_err(|e| bad(&e.to_string()))
}
fn bad(why: &str) -> EngineError { EngineError::Format(format!("parts v2: {why}")) }
fn checked(format: &str, is: &str, version: u32) -> Result<(), EngineError> {
    if format != is { return Err(bad(&format!("not an {is}"))) }
    if version != V2_FORMAT { return Err(bad(&format!("version {version} (this engine reads {V2_FORMAT})"))) }
    Ok(())
}

/// A drawing across, its curves' own reach and not their handles'.
fn across(nodes: &[Node]) -> P {
    let mut out = [f64::INFINITY, f64::NEG_INFINITY];
    all_paths(nodes, &ID, &mut |p, m| {
        let mut a = 0.0;
        let mut see = |x: f64| out = [out[0].min(x), out[1].max(x)];
        for s in p.d.iter().map(|s| s.map(&mut |q| ap(m, q))) {
            // (where its slope is none: its handles as a square's roots)
            let (b, c, d) = match s { Seg::M(q) | Seg::L(q) => { a = q[0]; see(a); continue } Seg::Z => continue, Seg::Q(q, r) => (a + (q[0] - a) * 2.0 / 3.0, r[0] + (q[0] - r[0]) * 2.0 / 3.0, r[0]), Seg::C(q, r, t) => (q[0], r[0], t[0]) };
            let (k2, k1, k0) = (d - 3.0 * c + 3.0 * b - a, 2.0 * (c - 2.0 * b + a), b - a);
            let root = (k1 * k1 - 4.0 * k2 * k0).max(0.0).sqrt();
            for t in if k2.abs() < 1e-9 { [-k0 / k1, 1.0] } else { [(-k1 + root) / (2.0 * k2), (-k1 - root) / (2.0 * k2)] } {
                if t > 0.0 && t < 1.0 { let u = 1.0 - t; see(u * u * u * a + 3.0 * u * u * t * b + 3.0 * u * t * t * c + t * t * t * d) }
            }
            see(d);
            a = d;
        }
    });
    out
}

impl Shoe {
    fn of(j: &ShoeJson) -> Result<Shoe, String> {
        let sides = [nodes_or_none(&j.l)?, nodes_or_none(&j.r)?];
        let bend = match &j.bend {
            None => None,
            Some(b) => { let of = |s: &str| -> Result<Arc<Markup>, String> {
                let mut paths = vec![];
                all_paths(&nodes_or_none(b.get(s).ok_or("a sock's bend")?)?, &ID, &mut |p, m| paths.push(Path { m: *m, ..p.clone() }));
                Ok(Arc::new(Markup::of(paths)))
            }; Some([of("L")?, of("R")?]) }
        };
        let span = [across(&sides[0]), across(&sides[1])];
        if span.iter().flatten().any(|v| !v.is_finite()) || j.up.as_ref().is_some_and(Vec::is_empty) { return Err("a shoe".into()) }
        Ok(Shoe { bare: [0, 1].map(|s| each_path(&sides[s], &mut |p| if p.paint.skin() { vec![] } else { vec![Node::Path(p.clone())] })), span, sides, boot: j.boot.filter(|b| *b != 0.0), boot_r: j.boot_r, over: j.over,
                  fill: j.fill.as_deref().map(Arc::from), colour: j.colour.as_ref().map(|(c, n)| (Arc::from(&**c), Arc::from(&**n))), up: j.up.as_ref().map(|u| u.iter().map(|(y, c)| (*y, Arc::from(&**c))).collect()), bend,
                  side: j.side.as_ref().map(Side::of).transpose()?, toe: [None; 2], sock_foot: [None, None], join: SIDE_JOIN })
    }
    /// the name of a colour of a sock's on a drawing that is not its own
    fn named(&self, c: &str) -> Option<Arc<str>> { self.colour.as_ref().filter(|(f, _)| f.eq_ignore_ascii_case(c)).map(|(_, n)| n.clone()) }
    /// whose each piece is, for the page: those `of` picks
    fn marked(mut self, whose: &str, of: fn(&Paint) -> bool) -> Shoe {
        self.sides = self.sides.map(|n| each_path(&n, &mut |p| { let own = vec![Node::Path(p.clone())]; if of(&p.paint) { marked(&format!("id=\"own-{whose}\""), own) } else { own } }));
        self
    }
    /// a shoe over a sock: the foot's skin in its colour
    fn over_sock(mut self, sock: &Shoe, own: bool) -> Shoe {
        if let Some(c) = &sock.fill { self.sides = self.sides.map(|n| each_path(&n, &mut |p| if p.paint.skin() {
            let foot = vec![Node::Path(Path { paint: Paint { fill: Some(c.clone()), name: sock.named(c), ..p.paint.clone() }, ..p.clone() })];
            if own { marked("id=\"own-sock\"", foot) } else { foot }
        } else { vec![Node::Path(p.clone())] })) }
        self
    }
}

impl Kit {
    pub fn from_json(bytes: &[u8]) -> Result<Kit, EngineError> {
        let f: KitFile = told(bytes)?;
        checked(&f.format, "avatar-v2-kit", f.version)?;
        if !(f.fps.is_finite() && f.fps > 0.0) || !f.legs.contains_key("") { return Err(bad("the kit's fps or legs")) }
        let rig = Rig::of(f.rig).map_err(|e| bad(&e))?;
        let make = || -> Result<_, String> { let arms = [Arm::of(&rig, 0)?, Arm::of(&rig, 1)?]; let skin = body_skin(&rig, &arms, &f.body)?; Ok((arms, skin)) };
        let (arms, skin) = make().map_err(|e| bad(&e))?;
        let calf = |s: usize| { let mut paths = vec![]; all_paths(&rig.elements[rig.sample_calf[s]].nodes, &ID, &mut |p, m| paths.push(Path { m: *m, ..p.clone() })); Markup::of(paths) };
        let span = |s: usize| rig.sample_shoe[s].iter().map(|i| across(&rig.elements[*i].nodes)).fold([f64::INFINITY, f64::NEG_INFINITY], |a, b| [a[0].min(b[0]), a[1].max(b[1])]);
        let [Some(l), Some(r)] = f.body.joints.both() else { return Err(bad("the body's joints")) };
        let feet = |s: usize| rig.sample_shoe[s].iter().flat_map(|i| rig.elements[*i].nodes.clone()).collect::<Nodes>();
        let made = || -> Result<_, String> { Ok((f.feet.sample.as_ref().map(Side::of).transpose()?, f.feet.skin.iter().map(|m| nodes_or_none(m)).collect::<Result<Vec<_>, _>>()?)) };
        let (side, side_skin) = made().map_err(|e| bad(&e))?;
        let sample_feet = Shoe { sides: [feet(0), feet(1)], bare: [feet(0), feet(1)], span: [span(0), span(1)], boot: Some(SAMPLE_BOOT), boot_r: None, over: false, fill: None, colour: None, up: None, bend: None,
                                 side, toe: [None; 2], sock_foot: [None, None], join: SIDE_JOIN };
        let sample_ring = item::body_ring(&f.body, l.shoulder[1]).map_err(|e| bad(&e))?;
        Ok(Kit { waist: f.waist, sample_feet, side_skin, sample_ring, arms, joints: [l, r], skin, legs: f.legs, sample_calf: [calf(0), calf(1)], sample_span: [span(0), span(1)], rig, fps: f.fps, grip_left: f.grip_left })
    }
    /// heldPlace: from the studio's drawing of what a hand holds to the forearm's space
    fn held(&self, s: usize) -> M {
        let (r, j) = (self.rig.rest_w[fore(s)], &self.joints[s]);
        let (h, c) = (ap(&r, self.arms[s].hand), ap(&r, self.rig.pivots[fore(s)]));
        mul(&inv(&r), &mul(&tr(h[0], h[1]), &mul(&rot_at(angle(c, h) - angle(j.elbow, j.hand), [0.0; 2]), &tr(-j.hand[0], -j.hand[1]))))
    }
    /// bothPlace: what both hold goes with the middle of the hands and leans as the line between them does (`left`: with the left hand)
    fn held_by_both(&self, w: &[M; 11], left: bool) -> M {
        let hands = |w: &[M; 11]| [0, 1].map(|s| ap(&w[fore(s)], self.arms[s].hand));
        let (now, rest) = (hands(w), hands(&self.rig.rest_w));
        let k = if left { 0.0 } else { 0.5 };
        let (to, from) = (mix(now[0], now[1], k), mix(self.joints[0].hand, self.joints[1].hand, k));
        mul(&tr(to[0], to[1]), &mul(&rot_at(angle(now[0], now[1]) - angle(rest[0], rest[1]), [0.0; 2]), &tr(-from[0], -from[1])))
    }
    /// each motion's name, last frame, the studio motion of its face, and the face it steers itself
    pub(crate) fn motions(&self) -> impl Iterator<Item = (&String, usize, &Option<(String, f64)>, &[(String, Keys)])> { self.rig.motions.iter().map(|(n, m)| (n, m.frames, &m.face, &m.look[..])) }
    pub(crate) fn round_of(&self, motion: &str) -> Option<[usize; 3]> { self.rig.motions.get(motion)?.round }
    pub(crate) fn xform(&self) -> M { self.rig.xform }
}

/// A frame of the clothes worn: what lies under the engine's back hair, under the rest it draws, and over them; and
/// where the head, what turns with the face and what goes with the chest are put.
/// (`at`, then the torso, each hand, both and both with the left's grip: what is carried there), and how much of what the left hand, the right and both hold shows.
pub(crate) struct Frame { pub(crate) runs: [Vec<flat::Leaf>; 3], pub(crate) at: [M; 8], pub(crate) held: [f64; 3] }
pub(crate) use flat::{subs, Leaf};
pub(crate) use rig::{curve, Keys};

/// An avatar's items of parts v2, put on.
pub(crate) struct Wearing { pub(crate) kit: Arc<Kit>, outfit: Outfit }

impl Wearing {
    pub(crate) fn of(kit: &Arc<Kit>, items: &[&[u8]]) -> Result<Wearing, EngineError> { Wearing::shown(kit, items, None) }
    fn shown(kit: &Arc<Kit>, items: &[&[u8]], page: Option<bool>) -> Result<Wearing, EngineError> {
        let mut worn = Parts::default();
        for bytes in items {
            let f: ItemFile = told(bytes)?;
            checked(&f.format, "avatar-v2-item", f.version)?;
            fn wear<T>(on: &mut Option<T>, new: Option<T>, id: &str) -> Result<(), EngineError> {
                if new.is_some() { if on.is_some() { return Err(bad(&format!("{id}: worn over another of its kind"))) } *on = new }
                Ok(())
            }
            wear(&mut worn.top, f.parts.top, &f.id)?;
            wear(&mut worn.bottom, f.parts.bottom, &f.id)?;
            wear(&mut worn.shoes, f.parts.shoes, &f.id)?;
            wear(&mut worn.socks, f.parts.socks, &f.id)?;
            wear(&mut worn.special, f.parts.special, &f.id)?;
            worn.sample_shoes |= f.parts.sample_shoes;
        }
        if worn.special.is_some() && (worn.top.is_some() || worn.bottom.is_some() || worn.shoes.is_some() || worn.socks.is_some()) { return Err(bad("an item over the whole body goes with no other")) }
        Ok(Wearing { outfit: Outfit::of(kit, &worn, page).map_err(|e| bad(&e))?, kit: kit.clone() })
    }

    /// A motion at a frame (at rest: a name the kit has not).
    fn drawn(&self, motion: &str, frame: f64) -> (draw::Drawn, [M; 8]) {
        let st = self.kit.rig.motions.get(motion).map_or_else(|| self.kit.rig.rest.clone(), |m| self.kit.rig.state(m.fitted(&self.outfit.hold), frame));
        let (d, w) = draw::draw(&self.kit, &self.outfit, &st);
        let ([a, b, c], x) = (self.kit.rig.places(&st, &w), self.kit.rig.xform);
        let hand = |s: usize| mul(&w[fore(s)], &mul(&self.kit.held(s), &x));
        (d, [a, b, c, mul(&w[TORSO], &x), hand(0), hand(1), mul(&self.kit.held_by_both(&w, false), &x), mul(&self.kit.held_by_both(&w, true), &x)])
    }
    pub(crate) fn frame(&self, motion: &str, frame: f64) -> Frame {
        let (d, at) = self.drawn(motion, frame);
        let mut f = flat::Flat::new(&d.names);
        Frame { runs: [0, 1, 2].map(|i| f.shapes(&d.runs[i])), at, held: self.kit.rig.motions.get(motion).map_or([1.0; 3], |m| m.fitted(&self.outfit.hold).held(frame)) }
    }
}

impl Wearing {
    /// What a motion draws round the figure at a frame (effects.rs): behind all of it, and in front.
    pub(crate) fn effects(&self, motion: &str, frame: f64) -> [Vec<Leaf>; 2] {
        let rig = &self.kit.rig;
        let Some(m) = rig.motions.get(motion).map(|m| m.fitted(&self.outfit.hold)).filter(|m| !m.effects.is_empty()) else { return Default::default() };
        let w = if m.effects.iter().any(|e| e.on().is_some()) { draw::placed(&self.kit, &self.outfit, &rig.state(m, frame)).1 } else { rig.rest_w };
        effects::shapes(&m.effects, frame, m.frames as f64, &|b| mul(&w[b], &inv(&rig.rest_w[b])))
    }
    /// The FX layers of a motion.
    pub(crate) fn fx(&self, motion: &str) -> &[(crate::FxPlace, crate::Fx)] { self.kit.rig.motions.get(motion).map_or(&[], |m| &m.fx) }
    /// The head, the body and the hands (the left of the picture first) in a motion at a frame, from where they rest; and the lab with
    /// what turns with the face.
    pub(crate) fn moved(&self, motion: &str, frame: f64) -> [M; 5] {
        let rig = &self.kit.rig;
        let st = rig.motions.get(motion).map_or_else(|| rig.rest.clone(), |m| rig.state(m.fitted(&self.outfit.hold), frame));
        let w = draw::placed(&self.kit, &self.outfit, &st).1;
        let [h, t, l, r] = [HEAD, TORSO, fore(0), fore(1)].map(|b| mul(&w[b], &inv(&rig.rest_w[b])));
        [h, t, l, r, rig.places(&st, &w)[1]]
    }
    /// What goes round by itself at a frame of its own (at the kit's fps): under the rest the engine draws, and over it.
    pub(crate) fn round(&self, f: f64) -> Option<[Vec<Leaf>; 2]> {
        let l = self.outfit.special.as_ref()?.round.as_ref()?;
        Some(l.shapes(f.round().rem_euclid(l.frames as f64) as usize))
    }
}

/// The clothes for the studio's page: the body as it is posed there, as SVG text (write.rs). A trial: the page still draws
/// them itself but for `?draw=engine` (docs/parts-v2.md 「엔진이 직접 그리기」).
pub struct Page { kit: Arc<Kit>, worn: Option<Wearing>, at: Vec<f64>, bend: Option<bend::TorsoMove> }
impl Page {
    pub fn new(kit: &[u8]) -> Result<Page, EngineError> { Ok(Page { kit: Arc::new(Kit::from_json(kit)?), worn: None, at: vec![], bend: None }) }
    /// The items' files; `own`: each piece says whose it is (the page's ownMarks).
    pub fn wear(&mut self, items: &[&[u8]], own: bool) -> Result<(), EngineError> { self.worn = Some(Wearing::shown(&self.kit, items, Some(own))?); Ok(()) }
    /// The joints' ranges as they are on the page now ({bone: [least, most]}).
    pub fn ranged(&mut self, rules: &[u8]) -> Result<(), EngineError> {
        let rules = told(rules)?;
        let outfit = self.worn.take().map(|w| w.outfit);
        Arc::get_mut(&mut self.kit).ok_or_else(|| bad("the kit is in use"))?.rig.ranged(&rules).map_err(|e| bad(&e))?;
        self.worn = outfit.map(|outfit| Wearing { kit: self.kit.clone(), outfit });
        Ok(())
    }
    /// A state of the page's (page.html: motionState, the sliders'), before the joints' ranges are kept.
    pub fn svg(&mut self, state: &[u8]) -> Result<String, EngineError> {
        let w = self.worn.as_ref().ok_or_else(|| bad("nothing is worn"))?;
        let posed: PosedJson = told(state)?;
        let st = self.kit.rig.posed(&posed).map_err(|e| bad(&e))?;
        let (mut d, at) = draw::draw(&self.kit, &w.outfit, &st);
        self.at = at.iter().flatten().chain(&self.kit.rig.ruled(&st, &w.outfit.hold).angles).copied().collect();
        if let Some(l) = w.outfit.special.as_ref().and_then(|s| s.round.as_ref()) {
            let f = (posed.clock * self.kit.fps).round().rem_euclid(l.frames as f64) as usize;
            for (i, side) in ["back", "front"].iter().enumerate() {
                let kids = l.sides[i].iter().enumerate().flat_map(|(n, t)| marked(&format!("id=\"loop-{side}-{n}\""), t.at(f))).collect::<Nodes>();
                d.runs[i + 1].splice(0..0, kids);
            }
        }
        let svg = write::frame(&d);
        self.bend = d.bend;
        Ok(svg)
    }
    /// How the top's body bends in the last drawing (TorsoMove::told; empty: it does not), and where a point of it goes.
    pub fn bend(&self) -> Vec<f64> { self.bend.as_ref().map_or_else(Vec::new, |b| b.told()) }
    pub fn bent(&self, x: f64, y: f64) -> Vec<f64> { self.bend.as_ref().map_or_else(Vec::new, |b| b.go([x, y]).to_vec()) }
    /// Where the bones of the last drawing are, in the order of BONES: six numbers each, then each one's angle.
    pub fn at(&self) -> Vec<f64> { self.at.clone() }
}

impl Outfit {
    fn of(kit: &Kit, p: &Parts, page: Option<bool>) -> Result<Outfit, String> {
        let own = page == Some(true);
        let (rig, cx) = (&kit.rig, kit.rig.cx());
        let mut legs = match &p.bottom {
            None => None,
            Some(b) => {
                let mut bottom = Leg::of(rig, &b.legs)?;
                let mut skin = Leg::of(rig, kit.legs.get(&b.skin).or_else(|| kit.legs.get("")).ok_or("the kit's legs")?)?;
                if !bottom.pelvis_raw.is_empty() {
                    let raw = |l: &Leg| [7, 8, 9, 10].map(|b| if l.raw_base[b].is_empty() { l.raw[b].paths.clone() } else { l.raw_base[b].paths.clone() }).concat();
                    let (own, bare) = (Markup::of(raw(&bottom)), Markup::of(raw(&skin)));
                    let hips = if bottom.pelvis_base.is_empty() { &bottom.pelvis_raw } else { &bottom.pelvis_base };
                    let sides = SideRows { out: side_rows(cx, [hips, &own], false), inn: side_rows(cx, [&own], true), skin: side_rows(cx, [&bare], false), knee: skin.knee_y.map(|y| y.unwrap_or(f64::NAN)) };
                    if sides.out.iter().any(Vec::is_empty) || sides.knee.iter().any(|k| k.is_nan()) { return Err("a bottom's sides".into()) }
                    (bottom.sides, skin.sides, skin.bare) = (Some(sides.clone()), Some(sides), true);
                }
                Some(Legs { bottom, skin })
            }
        };
        let special = match &p.special { None => None, Some(s) => Some(Special { feet: nodes_or_none(&s.feet)?, tail: nodes_or_none(&s.tail)?, body: nodes_or_none(&s.body)?, foot: s.foot, over: s.over, pivot: s.pivot.unwrap_or_default(), round: s.round.as_ref().map(Loop::of).transpose()? }) };
        let skirt = legs.as_ref().map(|l| &l.bottom).filter(|l| l.skirt);
        let hold = Hold { skirt: skirt.is_some(), long: skirt.is_some_and(|l| l.dress && l.skirt_hem >= DRESS_LONG), special: special.is_some(), rules: legs.as_ref().and_then(|l| l.bottom.rules.clone()), skirt_low: skirt.map_or(0.0, |l| l.skirt_hem) };
        if let Some(l) = legs.as_mut() { let long = hold.long || hold.special; (l.bottom.long, l.skin.long) = (long, long) }
        let top = match &p.top { None => None, Some(t) => Some(put_on(rig, &kit.arms, t, legs.as_mut().map(|l| &mut l.bottom), kit.waist.as_ref())?) };
        let as_worn = |s: &ShoeJson, whose: &str, of: fn(&Paint) -> bool| Shoe::of(s).map(|k| if own { k.marked(whose, of) } else { k });
        let socks = p.socks.as_ref().map(|s| as_worn(s, "sock", |_| true)).transpose()?;
        let shoe = p.shoes.as_ref().map(|s| as_worn(s, "foot", Paint::skin)).transpose()?;
        let shoe_is_sock = shoe.is_none() && !p.sample_shoes;
        let shoe = match (shoe, &socks) { (Some(o), Some(s)) => Some(o.over_sock(s, own)), (Some(o), None) => Some(o), (None, s) => s.clone().filter(|_| shoe_is_sock) };
        Ok(Outfit { top, legs, shoe, shoe_is_sock, socks, special, hold, hem_rest: Default::default(), page })
    }
}

#[cfg(test)]
mod test {
    use super::*;
    use std::io::BufRead;

    #[derive(Deserialize)]
    struct Page { items: Vec<String>, motion: String, frame: f64, svg: String, at: [M; 3] }

    /// AVATAR_V2_PAGES: other frames of the page than engine/fixtures/worn_reference.js's, one a line, against AVATAR_V2_KIT (what v2_kit.js wrote)
    #[test]
    fn the_engine_draws_what_the_page_draws() {
        let made = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn");
        let told = |k: &str, or: &str| std::env::var(k).map_or_else(|_| made.join(or), Into::into);
        let dir = told("AVATAR_V2_KIT", "v2");
        let kit = Arc::new(Kit::from_json(&std::fs::read(dir.join("kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap());
        let pages = std::fs::File::open(told("AVATAR_V2_PAGES", "pages.jsonl")).unwrap();
        let lines = std::sync::Mutex::new(std::io::BufReader::new(pages).lines());
        let found = std::sync::Mutex::new((0, std::collections::BTreeMap::<String, (usize, String)>::new(), 0f64));
        std::thread::scope(|s| for _ in 0..8 { s.spawn(|| compare(&kit, &dir, &lines, &found)); });
        let (n, bad, worst) = found.into_inner().unwrap();
        println!("{n} frames, {} outfits off, worst of the rest {worst:.3}", bad.len());
        for (id, (k, e)) in &bad { println!("OFF {id} x{k} {e}") }
        assert!(bad.is_empty() && n > 0);
    }

    type Found = std::sync::Mutex<(usize, std::collections::BTreeMap<String, (usize, String)>, f64)>;
    fn compare(kit: &Arc<Kit>, dir: &std::path::Path, lines: &std::sync::Mutex<std::io::Lines<std::io::BufReader<std::fs::File>>>, found: &Found) {
        let mut worn: (Vec<String>, Option<Wearing>) = (vec![], None);
        let mut worst = 0f64;
        loop {
            let Some(line) = lines.lock().unwrap().next() else { break };
            let p: Page = serde_json::from_str(&line.unwrap()).unwrap();
            if worn.0 != p.items {
                let files: Vec<_> = p.items.iter().map(|id| std::fs::read(dir.join("items").join(format!("{id}.json"))).unwrap()).collect();
                worn = (p.items.clone(), Some(Wearing::of(kit, &files.iter().map(|f| &f[..]).collect::<Vec<_>>()).unwrap_or_else(|e| panic!("{:?}: {e}", p.items))));
            }
            let (d, at) = worn.1.as_ref().unwrap().drawn(&p.motion, p.frame);
            let page = read(&p.svg).unwrap_or_else(|| panic!("the page's {} {}", p.motion, &p.svg[..p.svg.len().min(200)]));
            let none = HashMap::new();
            let mut theirs = flat::Flat::new(&none).leaves(&page);
            theirs.retain(|l| &*l.fill != "#616161"); // (the page's backdrop)
            let live = |l: &flat::Leaf| l.what().is_some_and(|w| w.starts_with("live:"));
            let theirs: Vec<Vec<_>> = theirs.split(live).map(|r| r.to_vec()).collect();
            let mut f = flat::Flat::new(&d.names);
            let round = worn.1.as_ref().unwrap().outfit.special.as_ref().and_then(|s| s.round.as_ref()).map(|l| [0, 1].map(|i| l.sides[i].iter().flat_map(|t| t.at(p.frame as usize % l.frames)).collect::<Nodes>()));
            let mut ours = |i: usize| { let mut l = f.leaves(&d.runs[i]); if let Some(r) = round.as_ref().filter(|_| i > 0) { l.extend(f.leaves(&r[i - 1])) } l.retain(|l| l.item().is_none()); l };
            let mut off: Option<String> = at.iter().flatten().zip(p.at.iter().flatten()).any(|(a, b)| (a - b).abs() > 1e-3).then(|| format!("places {at:?} {:?}", p.at));
            if theirs.len() != 3 { off = Some(format!("{} runs", theirs.len())) } else {
                for i in 0..3 { match flat::test::apart_by(&ours(i), &theirs[i]) { Ok(w) => worst = worst.max(w), Err(e) => { off.get_or_insert(format!("run {i} {e}")); } } }
            }
            let mut to = found.lock().unwrap();
            to.0 += 1;
            to.2 = to.2.max(worst);
            if let Some(e) = off { to.1.entry(p.items.join(",")).or_insert((0, format!("{} {}: {e}", p.motion, p.frame))).0 += 1 }
        }
    }

    /// The cloth filled in by an armhole stays on the shoulder: on a narrow strap it came out into the neck's hole (setup051, every pose).
    #[test]
    fn the_cloth_by_an_armhole_is_no_wider_than_its_strap() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let kit = Arc::new(Kit::from_json(&std::fs::read(dir.join("kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap());
        for (id, corner, widest) in [("setup051", 92.387, 2.6), ("setup055", 92.387, 2.6), ("setup056", 92.387, 2.6), ("top/top014", 86.313, 4.6), ("top/top029", 87.623, 4.6)] {
            let worn = Wearing::of(&kit, &[&std::fs::read(dir.join(format!("items/{id}.json"))).unwrap()]).unwrap();
            let flare = worn.outfit.top.as_ref().unwrap().placed.flare[0].as_ref().unwrap();
            let wide = bounds(points(&flare.d))[2] - corner;
            assert!(if widest < 4.6 { wide > 0.5 && wide <= widest } else { (wide - widest).abs() < 1e-6 }, "{id} {wide}");
        }
    }

    /// What write.rs writes, read again, is the drawing it was given.
    #[test]
    fn the_text_of_a_frame_is_the_frame() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let file = |id: &str| std::fs::read(dir.join(format!("items/{id}.json"))).unwrap();
        let mut page = super::Page::new(&std::fs::read(dir.join("kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap();
        for ids in [&["top/top001", "bottom/bottom001", "shoes/shoes001"][..], &["top/top020", "bottom/bottom013", "socks/socks001"], &["setup017"], &["setup036"]] {
            page.wear(&ids.iter().map(|id| file(id)).collect::<Vec<_>>().iter().map(|f| &f[..]).collect::<Vec<_>>(), true).unwrap();
            for (motion, frame) in [("lunge", 20.0), ("squat", 17.0), ("auto_think", 40.0), ("shy", 30.0)] {
                let d = page.worn.as_ref().unwrap().drawn(motion, frame).0;
                let none = HashMap::new();
                let text = write::frame(&d);
                assert!(text.contains("id=\"own-late\""), "{ids:?} {motion}");
                let read = read(&text).unwrap();
                let mut theirs = flat::Flat::new(&none).leaves(&read);
                theirs.retain(|l| !l.what().is_some_and(|w| w.starts_with("live:")));
                let mut f = flat::Flat::new(&d.names);
                let mut ours: Vec<_> = d.runs.iter().flat_map(|r| f.leaves(r)).collect();
                ours.retain(|l| l.item().is_none());
                assert!(!ours.is_empty());
                flat::test::apart_by(&theirs, &ours).unwrap_or_else(|e| panic!("{ids:?} {motion} {frame}: {e}"));
            }
        }
    }

    /// The marks the page asks for change nothing drawn: a bare shoulder in a marked group was left out of the clip of the body's side.
    #[test]
    fn the_pages_marks_change_nothing_drawn() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let kit = std::fs::read(dir.join("kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh");
        let app = Arc::new(Kit::from_json(&kit).unwrap());
        let mut page = super::Page::new(&kit).unwrap();
        for (ids, motion, frame) in [(&["setup051"][..], "auto_scared", 17.0), (&["setup055"], "auto_celebrate", 59.0), (&["top/top029", "bottom/bottom027", "socks/socks012"], "surprise", 40.0)] {
            let files: Vec<_> = ids.iter().map(|id| std::fs::read(dir.join(format!("items/{id}.json"))).unwrap()).collect();
            let files: Vec<_> = files.iter().map(|f| &f[..]).collect();
            page.wear(&files, true).unwrap();
            let [ours, theirs] = [&Wearing::of(&app, &files).unwrap(), page.worn.as_ref().unwrap()].map(|worn| {
                let d = worn.drawn(motion, frame).0;
                let mut f = flat::Flat::new(&d.names);
                let mut all: Vec<_> = d.runs.iter().flat_map(|r| f.leaves(r)).collect();
                all.retain(|l| l.item().is_none() && !l.what().is_some_and(|w| w.starts_with("live:")));
                all
            });
            flat::test::apart_by(&ours, &theirs).unwrap_or_else(|e| panic!("{ids:?}: {e}"));
        }
    }

    /// 색종이 on the body, over an item worn whole: the app was given no place for it, and it was not drawn.
    #[test]
    fn what_is_on_the_body_has_its_place_over_an_item_worn_whole() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let kit = Arc::new(Kit::from_json(&std::fs::read(dir.join("kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap());
        for id in ["spitem001", "spitem003", "spitem004"] {
            let worn = Wearing::of(&kit, &[&std::fs::read(dir.join(format!("items/{id}.json"))).unwrap()]).unwrap();
            let marks: Vec<_> = worn.frame("squat", 17.0).runs.iter().flatten().filter_map(Leaf::item).collect();
            assert_eq!(marks, [(draw::ON_TORSO, false), (draw::ON_TORSO, true)], "{id}");
        }
    }

    /// A straight elbow's cut is painted under both halves (top034's hairline); folded past a right angle, a half's corner past
    /// the other's outer edge is cut off, and none on sleeves of one width.
    #[test]
    fn an_elbow_is_filled_and_its_teeth_are_cut() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let kit = Arc::new(Kit::from_json(&std::fs::read(dir.join("kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap());
        let elbows = |id: &str, bent: f64| {
            let worn = Wearing::of(&kit, &[&std::fs::read(dir.join(format!("items/top/{id}.json"))).unwrap()]).unwrap();
            let mut st = kit.rig.rest.clone();
            for (s, way) in [(0, 1.0), (1, -1.0)] { st.angles[fore(s)] += way * bent }
            let w = kit.rig.worlds(&st);
            [0, 1].map(|s| { let f = draw::fillet(&kit.rig, &w, worn.outfit.top.as_ref().unwrap().placed.elbow[s].as_ref()); (f.fill.len(), f.trim.iter().filter(|s| matches!(s, Seg::Z)).count()) })
        };
        assert!(elbows("top034", 0.0).iter().all(|e| e.0 >= 3));
        for (id, teeth) in [("top013", 2), ("top034", 2), ("top001", 0)] { assert_eq!(elbows(id, -150.0).map(|e| e.1), [teeth; 2], "{id}") }
    }

    #[test]
    fn what_is_open_at_the_left_hand_stays_in_it() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let kit = Kit::from_json(&std::fs::read(dir.join("kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap();
        assert!(!kit.grip_left.is_empty());
        for (_, m) in &kit.rig.motions {
            let w = kit.rig.worlds(&kit.rig.state(m, 20.0));
            let (at, hand) = (ap(&kit.held_by_both(&w, true), kit.joints[0].hand), ap(&w[fore(0)], kit.arms[0].hand));
            assert!((at[0] - hand[0]).hypot(at[1] - hand[1]) < 1e-9);
        }
    }

    /// The places of a JSON value, as the keys and numbers that lead to each.
    fn spots(v: &serde_json::Value, at: &mut Vec<String>, out: &mut Vec<String>) {
        let mut into = |k: String, v: &serde_json::Value| { at.push(k); out.push(format!("/{}", at.join("/"))); spots(v, at, out); at.pop(); };
        match v {
            serde_json::Value::Object(o) => o.iter().for_each(|(k, v)| into(k.replace('~', "~0").replace('/', "~1"), v)),
            serde_json::Value::Array(a) => a.iter().enumerate().for_each(|(k, v)| into(k.to_string(), v)),
            _ => {}
        }
    }

    /// A file an app was sent broken is refused, or drawn somehow: it never takes the app down.
    #[test]
    fn a_broken_item_never_panics() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let kit = Arc::new(Kit::from_json(&std::fs::read(dir.join("kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap());
        let rounds: usize = std::env::var("AVATAR_V2_BROKEN").map_or(12, |n| n.parse().unwrap());
        let mut seed = 0x9e37_79b9_7f4a_7c15_u64;
        let mut pick = |n: usize| { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; (seed % n as u64) as usize };
        let (mut taken, mut refused, mut down) = (0, 0, std::collections::BTreeSet::new());
        std::panic::set_hook(Box::new(|i| if std::env::var("AVATAR_V2_BROKEN").is_ok() { eprintln!("{}", i.location().unwrap()) }));
        for id in ["top/top001", "top/top018", "top/top034", "bottom/bottom001", "bottom/bottom003", "shoes/shoes001", "socks/socks001", "setup017", "setup036", "setup033", "setup045", "spitem001", "spitem003", "spitem004"] {
            let file = std::fs::read(dir.join(format!("items/{id}.json"))).unwrap();
            let whole: serde_json::Value = serde_json::from_slice(&file).unwrap();
            let mut at = vec![];
            spots(&whole, &mut vec![], &mut at);
            at.retain(|a| a.starts_with("/parts/"));
            for _ in 0..rounds {
                let mut v = whole.clone();
                let spot = &at[pick(at.len())];
                let how = pick(7);
                let x = v.pointer_mut(spot).unwrap();
                *x = match (how, &*x) {
                    (0, _) => serde_json::Value::Null,
                    (1, serde_json::Value::Array(_)) => serde_json::json!([]),
                    (1, serde_json::Value::Object(_)) => serde_json::json!({}),
                    (2, serde_json::Value::Array(a)) => a[..a.len() / 2].to_vec().into(),
                    (3, serde_json::Value::String(t)) => t.chars().take(t.chars().count() / 2).collect::<String>().into(),
                    (4, serde_json::Value::String(t)) => t.replace(' ', " 0 ").into(),
                    (5, serde_json::Value::Number(_)) => serde_json::json!(-1e300),
                    (6, serde_json::Value::Number(_)) => serde_json::json!(9e5),
                    _ => serde_json::json!(0),
                };
                let (bytes, motions) = (v.to_string(), ["squat", "auto_think", "lunge"]);
                let went = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                    let w = Wearing::of(&kit, &[bytes.as_bytes()]).ok()?;
                    for m in motions { w.frame(m, 17.0); w.round(17.0); }
                    Some(())
                }));
                match went { Ok(Some(())) => taken += 1, Ok(None) => refused += 1, Err(_) => { down.insert(format!("{id} {spot} {how}")); } }
            }
        }
        let _ = std::panic::take_hook();
        println!("{taken} drawn, {refused} refused, {} down", down.len());
        assert!(down.is_empty() && taken > 0 && refused > 0, "{down:#?}");
    }
}
