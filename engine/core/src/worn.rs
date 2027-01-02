//! An outfit of parts v2 as the engine plays it (pipeline/parts_v2_body.py, docs/parts-v2.md 「데이터 내보내기」): its body's
//! drawing at every frame of its motions, worked out beforehand by the page that bends it; or its items put on the kit
//! (v2/, `wearing`), which the engine bends itself, frame by frame. The engine picks the frame
//! (`Span`s: which motion from which moment) and draws its own face, hair and hats with it (`compose`): they act, turn
//! and swing as on a body of parts v1.
use crate::assemble::Scene;
use crate::bundle::{FaceData, Held, MotionClip, MotionClips, Shared};
use crate::draw::{Line, Shape};
use crate::fx::FxPlace;
use crate::geom::{inv, mul, Mat};
use crate::performance::Performance;
use crate::v2::{curve, Keys, Kit, Wearing};
use crate::EngineError;
use serde::Deserialize;
use std::borrow::Cow;
use std::collections::{BTreeMap, HashMap};
use std::sync::{Arc, Mutex};

/// The version of the file this engine reads.
pub const BODY_FORMAT: u32 = 1;

/// The bones the body's drawing has moved already (parts_v2_avatar.BY_PAGE): a studio motion's moves of them are left
/// out, or the head would tilt twice.
const BY_BODY: [&str; 13] = ["root", "body", "neck", "head", "headitem", "upperarm_L", "forearm_L", "upperarm_R", "forearm_R",
                             "thigh_L", "shin_L", "thigh_R", "shin_R"];
/// What the engine draws besides the body (parts_v2_avatar.HEAD_SLOTS), and of it what goes with the face as it turns.
const LIVE_SLOTS: [&str; 7] = ["faceexpression", "hair", "headwear", "headitem", "faceitem", "beard", "facedeco"];
/// What the avatar carries: on the back and in the hands (parts_v2_avatar.BODY_SLOTS); under this band it lies behind the body.
const CARRIED_SLOTS: [&str; 2] = ["bditem", "bddeco"];
const BODY_BAND: f64 = 135.0;
/// The face's own band (the catalog's layerBands): hats, beards and glasses lie over it.
const FACE_BAND: f64 = 720.0;
const TURNING: [&str; 4] = ["faceexpression", "faceitem", "beard", "facedeco"];
/// Frames a motion let go of midway takes to its rest: this share of the frames it has left, within these.
const LEAVE: f64 = 0.8;
const LEAVE_FRAMES: [f64; 2] = [8.0, 20.0];
/// s a gesture may have begun before the moment a plan is taken up and still be played from its start.
const LATE: f64 = 0.5;
/// The largest number a shape or a place may hold: a wrong file draws nothing far off, and no coordinate overflows.
const MAX_AT: f32 = 1e5;

#[derive(Deserialize)]
struct FileJson { format: String, version: u32, fps: f64, xform: Mat, motions: BTreeMap<String, MotionJson>, outlines: Vec<OutlineJson>, shapes: Vec<(usize, f64, f64, f64, f64, f64, f64)> }
#[derive(Deserialize)]
struct MotionJson { face: Option<(String, f64)>, frames: Vec<FrameJson> }
#[derive(Deserialize)]
struct FrameJson { s: Vec<usize>, back: usize, head: usize, at: [Mat; 3] }
#[derive(Deserialize)]
struct OutlineJson { p: Vec<(Vec<f32>, bool)>, c: Paint, o: f32, w: Option<f32>, e: bool }
#[derive(Deserialize)]
#[serde(untagged)]
enum Paint { Rgb([f32; 3]), Named(String) }

/// A painted outline: a frame's shapes are outlines put in their places.
struct Piece {
    subs: Vec<(Vec<[f32; 6]>, bool)>,
    /// None: the avatar's own skin
    rgb: Option<[f32; 3]>,
    alpha: f32,
    line: Option<f32>,
    evenodd: bool,
}

struct Pose {
    shapes: Vec<usize>,
    /// how many of them lie under the engine's back hair, and under the rest it draws
    back: usize,
    head: usize,
    /// where the head, what turns with the face, and what goes with the chest are put (the studio's canvas -> the body's)
    at: [Mat; 3],
}

struct BodyMotion {
    /// the studio motion whose face goes with it, and how many of its frames a frame
    face: Option<(String, f64)>,
    /// the face it steers itself (pipeline/motion_v2.py FACE: channel -> keys, at its own frames)
    look: Vec<(String, Keys)>,
    /// the number of its last frame
    last: usize,
    /// (none: the engine bends the clothes itself)
    frames: Vec<Pose>,
}

/// A frame of clothes the engine bent: its shapes under the engine's back hair, under the rest it draws, and over them.
struct Bent { runs: [Vec<Bit>; 3], at: [Mat; 8], held: [f32; 3] }
/// A shape, or where what an avatar carries comes: its place, whether over that bone's shapes, and how much of it shows.
enum Bit { Piece(Piece), Item(Place, bool, f32) }
/// Frames of bent clothes kept: a screen shows each more than once, and avatars in the same clothes each have their own.
const KEPT: usize = 4;
/// Clothes the engine bends itself, and the frames bent last (the newest at the end) with their motion and number.
struct Rigged { on: Wearing, last: Mutex<Vec<(String, usize, Arc<Bent>)>>, /** of a motion, where its bones are at the frames asked for (what an FX layer lets go of) */ freed: Mutex<(String, HashMap<usize, [Mat; 5]>)> }

/// An outfit's body over its motions. Every motion begins and ends at the same rest.
pub struct WornBody { fps: f64, to_canvas: Mat, motions: BTreeMap<String, BodyMotion>, outlines: Vec<Piece>, shapes: Vec<(usize, Mat)>, rigged: Option<Rigged> }

/// A stretch of the app's clock in which the body plays a motion: from its first frame at `start`, or (`from`) let go
/// of at that frame and going on to its nearer end. Outside every span the body is at rest.
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct Span { motion: String, start: f64, end: f64, from: Option<f64>, rounds: Option<Rounds> }

/// A motion whose middle goes round another number of times than it is drawn (page.html WALK: a waddle as far as asked).
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Rounds { from: usize, len: usize, drawn: usize, times: usize, last: usize }
impl Rounds {
    pub(crate) fn last(&self) -> usize { self.last - self.drawn * self.len + self.times * self.len }
    /// The motion's own frame at one of the frames played: the drawn rounds one after another, over again, then its end.
    fn drawn_at(&self, f: f64) -> f64 {
        let (from, len) = (self.from as f64, self.len as f64);
        let gone = f - from;
        if gone < 0.0 { return f }
        if gone >= self.times as f64 * len { return gone - self.times as f64 * len + from + self.drawn as f64 * len }
        from + gone % (self.drawn as f64 * len)
    }
}

impl Span { fn drawn_at(&self, f: f64) -> f64 { self.rounds.map_or(f, |r| r.drawn_at(f)) } }

impl WornBody {
    pub fn from_json(bytes: &[u8]) -> Result<WornBody, EngineError> {
        let bad = |why: &str| EngineError::Format(format!("a worn body: {why}"));
        let f: FileJson = serde_json::from_slice(bytes).map_err(|e| bad(&e.to_string()))?;
        if f.format != "avatar-v2-body" {
            return Err(bad("not an avatar-v2-body"));
        }
        if f.version != BODY_FORMAT {
            return Err(bad(&format!("version {} (this engine reads {BODY_FORMAT})", f.version)));
        }
        let near = |v: &[f32]| v.iter().all(|x| x.abs() <= MAX_AT); // (not a number, or without end, is not)
        let turns = |m: &Mat| near(m) && (m[0] * m[3] - m[1] * m[2]).abs() > 1e-6;
        if !(f.fps.is_finite() && f.fps > 0.0) || !turns(&f.xform) || f.motions.is_empty() {
            return Err(bad("its fps, its place or its motions"));
        }
        let outlines = f.outlines.into_iter().map(|s| {
            let ok = s.p.iter().all(|(q, _)| q.len() % 6 == 0 && near(q)) && near(&[s.o, s.w.unwrap_or(0.0)]);
            let rgb = match s.c { Paint::Rgb(c) if near(&c) => Some(c), Paint::Named(n) if n == "skin" => None, _ => return Err(bad("a shape's paint")) };
            if !ok {
                return Err(bad("a shape's points"));
            }
            // (hundredths: a corner from the one before, its handles from the corner)
            let subs = s.p.iter().map(|(q, closed)| {
                let (mut x, mut y) = (0.0, 0.0);
                let points = q.chunks_exact(6).map(|c| {
                    (x, y) = (x + c[0], y + c[1]);
                    [x, y, x + c[2], y + c[3], x + c[4], y + c[5]].map(|v| v / 100.0)
                });
                (points.collect(), *closed)
            }).collect();
            Ok(Piece { subs, rgb, alpha: s.o, line: s.w, evenodd: s.e })
        }).collect::<Result<Vec<_>, _>>()?;
        let reach: Vec<f32> = outlines.iter().map(|p| p.subs.iter().flat_map(|(q, _)| q.iter().flatten()).fold(0.0, |m: f32, v| m.max(v.abs()))).collect();
        let shapes: Vec<(usize, Mat)> = f.shapes.into_iter().map(|(i, a, b, c, d, x, y)| (i, [a, b, c, d, x, y].map(|v| v as _))).collect();
        if !shapes.iter().all(|(i, m)| reach.get(*i).is_some_and(|r| near(m) && near(&[r * (m[0].abs() + m[2].abs()) + m[4].abs(), r * (m[1].abs() + m[3].abs()) + m[5].abs()]))) {
            return Err(bad("a shape's outline or place"));
        }
        let mut motions = BTreeMap::new();
        for (name, m) in f.motions {
            let ok = m.frames.len() >= 2 && m.face.as_ref().is_none_or(|(_, r)| r.is_finite() && *r > 0.0)
                && m.frames.iter().all(|p| p.s.iter().all(|&i| i < shapes.len()) && p.back <= p.head && p.head <= p.s.len() && p.at.iter().all(turns));
            if !ok {
                return Err(bad(&format!("the motion {name:?}")));
            }
            let frames = m.frames.into_iter().map(|p| Pose { shapes: p.s, back: p.back, head: p.head, at: p.at }).collect();
            motions.insert(name, BodyMotion { face: m.face, look: Vec::new(), last: Vec::len(&frames) - 1, frames });
        }
        Ok(WornBody { fps: f.fps, to_canvas: inv(&f.xform), motions, outlines, shapes, rigged: None })
    }

    /// Items of parts v2 (the bytes of their files: a top, a bottom, shoes, socks; or a one-piece outfit, with shoes or
    /// socks if it has none; or an item over the whole body) put on the kit: the kit's motions, bent by the engine. Without shoes the
    /// socks are the feet, without either the studio's sample shoes. Refuses two items of one kind and a file it cannot read.
    pub fn wearing(kit: &Arc<Kit>, items: &[&[u8]]) -> Result<WornBody, EngineError> {
        let motions = kit.motions().map(|(n, last, face, look)| (n.clone(), BodyMotion { face: face.clone(), look: look.to_vec(), last, frames: Vec::new() })).collect();
        Ok(WornBody { fps: kit.fps, to_canvas: inv(&kit.xform().map(|v| v as f32)), motions, outlines: Vec::new(), shapes: Vec::new(),
                      rigged: Some(Rigged { on: Wearing::of(kit, items)?, last: Mutex::default(), freed: Mutex::default() }) })
    }

    pub fn motion_names(&self) -> Vec<String> { self.motions.keys().cloned().collect() }

    /// A motion's length in seconds, or None for a name it has not.
    pub fn duration(&self, name: &str) -> Option<f64> { self.motions.get(name).map(|m| m.last as f64 / self.fps) }

    /// The motion an acting's gesture moves the body by (the studio's motions made v2: `st_` by hand, `auto_` converted).
    fn of_gesture(&self, name: &str) -> Option<String> {
        ["st_", "auto_"].iter().map(|p| format!("{p}{name}")).find(|n| self.motions.contains_key(n))
    }

    /// The bundle's shared data for an avatar in this body: the gestures the body plays move the face only.
    pub(crate) fn shared(&self, shared: &Shared) -> Shared {
        let mut s = shared.clone();
        for (name, clips) in &mut s.acting.gestures {
            if self.of_gesture(name).is_some() {
                clips.clips.iter_mut().for_each(|c| c.bones.retain(|b, _| !BY_BODY.contains(&b.as_str())));
            }
        }
        for (name, clips) in &mut s.acting.whole_faces {
            if self.of_gesture(name).is_some() {
                clips.clips.iter_mut().for_each(|c| c.bones.retain(|b, _| !BY_BODY.contains(&b.as_str())));
            }
        }
        s
    }

    /// The face of one of its motions as a fixed motion of the engine's (none in the bundle, or a motion with no face of
    /// the studio's: at rest).
    pub(crate) fn face_of(&self, name: &str, motions: &HashMap<String, Arc<MotionClips>>, data: &FaceData) -> Result<Option<MotionClips>, EngineError> {
        let Some(m) = self.motions.get(name) else { return Ok(None) };
        let found = m.face.as_ref().and_then(|(n, rate)| motions.get(n).map(|c| (c, *rate)));
        let steered = m.look.iter().any(|(ch, _)| ch != WIND);
        Ok(Some(match found {
            Some((c, rate)) => {
                let mut c = MotionClips::clone(c);
                c.fps = self.fps * rate;
                c.clips.iter_mut().for_each(|k| k.bones.retain(|b, _| !BY_BODY.contains(&b.as_str())));
                if steered { looked(&mut c, m, data) }
                c
            }
            None if steered => made_face(name, self.fps, m, data)?,
            None => MotionClips { name: name.into(), fps: self.fps, frames: m.last + 1, face_span: None,
                                  types: BTreeMap::from([("human".to_string(), 0)]), clips: vec![MotionClip::default()] },
        }))
    }

    /// How the hair is blown at each of the `frames` + 1 frames of a motion's face, if the motion says so (made_wind).
    pub(crate) fn wind_of(&self, name: &str, frames: usize) -> Option<Vec<f64>> {
        let m = self.motions.get(name)?;
        let keys = &m.look.iter().find(|(ch, _)| ch == WIND)?.1;
        Some((0..=frames).map(|f| curve(keys, f as f64 * m.last as f64 / frames.max(1) as f64)).collect())
    }

    /// A motion going round `times` times (None: not one that goes round).
    pub(crate) fn rounds(&self, motion: &str, times: usize) -> Option<Rounds> {
        let [from, len, drawn] = self.rigged.as_ref()?.on.kit.round_of(motion)?;
        Some(Rounds { from, len, drawn, times, last: self.motions.get(motion)?.last })
    }

    fn last(&self, motion: &str) -> f64 { self.motions.get(motion).map_or(0.0, |m| m.last as f64) }

    pub(crate) fn play(&self, motion: &str, start: f64) -> Span {
        Span { motion: motion.into(), start, end: start + self.last(motion) / self.fps, from: None, rounds: None }
    }

    fn leave(&self, motion: &str, from: f64, at: f64) -> Span {
        let last = self.last(motion);
        let len = (from.min(last - from) * LEAVE).clamp(LEAVE_FRAMES[0], LEAVE_FRAMES[1]);
        Span { motion: motion.into(), start: at, end: at + len / self.fps, from: Some(from), rounds: None }
    }

    /// The motion, the frame and how much of it shows of what is drawn round the figure (effects): of a motion let go of,
    /// what was there goes where it was, not back the way it came.
    pub(crate) fn effects_at<'a>(&self, spans: &'a [Span], now: f64) -> Option<(&'a str, f64, f64)> {
        let s = spans.iter().find(|s| s.start <= now && now < s.end)?;
        Some(match s.from {
            None => (&s.motion, s.drawn_at((now - s.start) * self.fps).min(self.last(&s.motion)), 1.0),
            Some(f) => (&s.motion, f, 1.0 - (now - s.start) / (s.end - s.start)),
        })
    }

    /// The motion and frame shown at a moment of the app's clock (None: at rest).
    pub(crate) fn at<'a>(&self, spans: &'a [Span], now: f64) -> Option<(&'a str, f64)> {
        let s = spans.iter().find(|s| s.start <= now && now < s.end)?;
        let (last, t) = (self.last(&s.motion), (now - s.start) * self.fps);
        let frame = match s.from {
            None => s.drawn_at(t),
            // a cubic from a frame a frame, as it was moving, to none at the nearer end
            Some(f0) => {
                let (len, end) = ((s.end - s.start) * self.fps, if f0 < last - f0 { 0.0 } else { last });
                let u = t / len;
                let (u2, u3) = (u * u, u * u * u);
                (2.0 * u3 - 3.0 * u2 + 1.0) * f0 + (u3 - 2.0 * u2 + u) * len + (3.0 * u2 - 2.0 * u3) * end
            }
        };
        Some((&s.motion, frame.clamp(0.0, last)))
    }

    /// What the body does over a plan: its gestures one after another, each let go of first when the next comes on (or
    /// at its `until`). `shown`: a plan taken up at a moment while the body shows this motion's frame: a gesture of the
    /// plan's that is it goes on, else it is let go of, and what the plan had begun before is not begun again.
    pub(crate) fn spans(&self, plan: &Performance, shown: Option<(f64, &str, f64)>) -> Vec<Span> {
        let mut asks: Vec<(f64, String, Option<f64>)> = plan.gestures().iter()
            .filter_map(|g| Some((plan.origin() + g.start, self.of_gesture(&g.name)?, g.until.map(|u| plan.origin() + u)))).collect();
        asks.sort_by(|a, b| a.0.total_cmp(&b.0));
        let (mut out, mut free): (Vec<Span>, f64) = (Vec::new(), f64::NEG_INFINITY);
        if let Some((now, motion, frame)) = shown {
            // (the gesture going on: the last the plan began of that motion, not over yet)
            let on = asks.iter().rposition(|(s, m, _)| *s <= now && m == motion && now < s + self.last(m) / self.fps + LATE);
            match on {
                Some(i) => {
                    let mut span = self.play(motion, now - frame / self.fps);
                    let until = asks[i].2.filter(|u| *u > now && *u < span.end);
                    asks.drain(..=i);
                    if let Some(u) = until {
                        let left = self.leave(motion, (u - span.start) * self.fps, u);
                        (span.end, free) = (u, left.end);
                        out.extend([span, left]);
                    } else {
                        out.push(span);
                    }
                }
                None => {
                    out.push(self.leave(motion, frame, now));
                    free = out[0].end;
                }
            }
            asks.retain(|a| a.0 > now - LATE);
        }
        for (start, motion, until) in asks {
            if let Some(i) = out.iter().rposition(|s| s.from.is_none() && s.end > start) {
                if out[i].start >= start { // (still waiting for the one before to be let go of: this one instead)
                    out.truncate(i);
                } else {
                    let left = self.leave(&out[i].motion, (start - out[i].start) * self.fps, start);
                    out[i].end = start;
                    free = left.end;
                    out.truncate(i + 1);
                    out.push(left);
                }
            }
            let mut span = self.play(&motion, start.max(free));
            let cut = until.filter(|u| *u > span.start && *u < span.end)
                .map(|u| self.leave(&motion, (u - span.start) * self.fps, u));
            if let Some(left) = cut {
                (span.end, free) = (left.start, left.end);
                out.extend([span, left]);
            } else {
                out.push(span);
            }
        }
        out
    }

    /// The spans of one motion played whole from `at`, what the body shows then let go of first (the moment it begins).
    pub(crate) fn one(&self, motion: &str, at: f64, shown: Option<(&str, f64)>, rounds: Option<Rounds>) -> (Vec<Span>, f64) {
        let mut out: Vec<Span> = shown.map(|(m, f)| self.leave(m, f, at)).into_iter().collect();
        let start = out.last().map_or(at, |s| s.end);
        let mut span = self.play(motion, start);
        if let Some(r) = rounds { (span.end, span.rounds) = (start + r.last() as f64 / self.fps, rounds) }
        out.push(span);
        (out, start)
    }

    /// The motion and the number of its frame shown (at rest: the first of any).
    fn frame(&self, shown: Option<(&str, f64)>) -> (&String, &BodyMotion, usize) {
        let (name, m, f) = match shown.and_then(|(n, f)| self.motions.get_key_value(n).map(|(n, m)| (n, m, f))) {
            Some(s) => s,
            None => self.motions.iter().next().map(|(n, m)| (n, m, 0.0)).expect("no body is made without motions"),
        };
        (name, m, (f.round() as usize).min(m.last))
    }
}

/// The face of a motion as often round as its body: the frames it is drawn in, over again.
pub(crate) fn round_face(c: &mut MotionClips, r: &Rounds) {
    let at: Vec<usize> = (0..=r.last()).map(|f| r.drawn_at(f as f64) as usize).collect();
    fn of<T: Copy>(v: &mut Vec<T>, at: &[usize]) { *v = at.iter().map(|&f| v[f.min(v.len() - 1)]).collect() }
    for k in &mut c.clips {
        k.bones.values_mut().for_each(|v| of(v, &at));
        k.morphs.values_mut().flat_map(BTreeMap::values_mut).for_each(|v| of(v, &at));
        k.opacity.values_mut().for_each(|v| of(v, &at));
        k.tints.values_mut().for_each(|(_, v)| of(v, &at));
    }
    c.frames = at.len();
    if let Some([_, b]) = &mut c.face_span { *b += r.last() as f64 - r.last as f64 }
}

/// The channel that blows the hair, and what a feeling's begin with (motion_v2.WIND, FEEL).
const WIND: &str = "wind";
const FEEL: &str = "feel_";

/// made_face over one of the motions' faces: that face, its look the motion's own.
fn looked(c: &mut MotionClips, m: &BodyMotion, data: &FaceData) {
    let last = c.frames.saturating_sub(1).max(1) as f64;
    let at = |ch: &str, f: usize| m.look.iter().find(|(n, _)| n == ch).map_or(0.0, |(_, k)| curve(k, f as f64 * m.last as f64 / last));
    for clip in &mut c.clips {
        let pupils = clip.bones.entry("pupils".into()).or_insert_with(|| vec![[0.0, 0.0, 0.0, 1.0, 1.0]; c.frames]);
        for (f, v) in pupils.iter_mut().enumerate() { (v[0], v[1]) = (data.gaze[0] * at("gaze_x", f), data.gaze[1] * at("gaze_y", f)) }
    }
}

/// made_face alone (pipeline/parts_v2_avatar.py): the face a motion steers itself, a pose of the face's channels a frame.
fn made_face(name: &str, fps: f64, m: &BodyMotion, data: &FaceData) -> Result<MotionClips, EngineError> {
    let own: Vec<_> = m.look.iter().filter(|(ch, _)| ch != WIND).collect();
    let poses = (0..=m.last).map(|f| {
        let at: BTreeMap<&str, f64> = own.iter().map(|(ch, k)| (ch.as_str(), curve(k, f as f64))).collect();
        let g = |ch: &str| at.get(ch).copied().unwrap_or(0.0);
        // (an eye shut by a wink or a smile is not blinked or narrowed as well)
        let shut = (1.0 - 2.0 * g("wink").max(g("eye_smile"))).max(0.0);
        let pose = at.iter().map(|(ch, v)| match ch.strip_prefix(FEEL) {
            Some(feel) => (format!("expr:{feel}"), *v),
            None => (ch.to_string(), if ch.starts_with("blink") || ch.starts_with("squint") { v * shut } else { *v }),
        }).collect();
        crate::face::controls(data, &pose)
    }).collect::<Result<Vec<_>, _>>()?;
    let (n, mut clip) = (poses.len(), MotionClip::default());
    for (f, c) in poses.iter().enumerate() {
        // (a feeling's turn or bow of the head: the head is the body's)
        for (b, v) in c.bones.iter().filter(|(b, _)| !BY_BODY.contains(&b.as_str()) && !data.head_turn.iter().any(|(t, _)| t == *b)) {
            clip.bones.entry(b.clone()).or_insert_with(|| vec![[0.0, 0.0, 0.0, 1.0, 1.0]; n])[f] = v.map(f64::from);
        }
        for (part, to) in &c.morphs { for (t, v) in to { clip.morphs.entry(part.clone()).or_default().entry(t.clone()).or_insert_with(|| vec![0.0; n])[f] = f64::from(*v) } }
        for (part, v) in &c.opacity { clip.opacity.entry(part.clone()).or_insert_with(|| vec![crate::face::rest_opacity(data, part); n])[f] = f64::from(*v) }
        for (role, (color, v)) in &c.tints { clip.tints.entry(role.clone()).or_insert_with(|| (color.clone(), vec![0.0; n])).1[f] = f64::from(*v) }
    }
    // (glasses over the eyes clear while the face says something: not for a look)
    let moved: Vec<f64> = own.iter().filter(|(ch, _)| !ch.starts_with("gaze_")).flat_map(|(_, k)| k.windows(2).filter(|w| w[0].1 != 0.0 || w[1].1 != 0.0).flat_map(|w| [w[0].0, w[1].0])).collect();
    let face_span = moved.iter().copied().reduce(f64::min).zip(moved.iter().copied().reduce(f64::max)).map(|(a, b)| [a, b]);
    Ok(MotionClips { name: name.into(), fps, frames: n, face_span, types: BTreeMap::from([("human".to_string(), 0)]), clips: vec![clip] })
}

fn with_spots([head, body, left, right, face]: [Mat; 5], spots: &[[f32; 2]; 3]) -> crate::fx::Moved {
    // (a spot: that point of the studio's canvas where the face has it, turned as the head is)
    let [eye_l, eye_r, mouth] = spots.map(|[x, y]| { let to = crate::geom::apply(&face, x, y); [head[0], head[1], head[2], head[3], to[0], to[1]] });
    [head, body, left, right, eye_l, eye_r, mouth]
}

/// Where the face has its eyes (the left of the picture first) and its mouth, on the studio's canvas (parts_v2_avatar.spots).
fn spots(scene: &Scene) -> [[f32; 2]; 3] {
    let [mut left, mut right, mut mouth] = [[212.5, 280.5], [275.2, 280.5], [268.5, 325.0]];
    let of = |name: &str| scene.layers.iter().find(|l| l.spec.name == name && scene.items[l.item_index].slot == "faceexpression");
    if let Some(l) = of("eye").or_else(|| of("eye_pupil")) {
        let mut at: Vec<[f32; 2]> = l.spec.paths.iter().flat_map(|p| &p.subs).filter(|s| !s.pts.is_empty()).map(|s| std::array::from_fn(|k| {
            let v = || s.pts.iter().map(|p| p[k]);
            (v().fold(f32::MAX, f32::min) + v().fold(f32::MIN, f32::max)) / 2.0 + [l.spec.x, l.spec.y][k]
        })).collect();
        at.sort_by(|a, b| a[0].total_cmp(&b[0]));
        if let [first, .., last] = at[..] { (left, right) = (first, last) }
        if let Some(b) = scene.items[l.item_index].bones.get("mouth") { mouth = [b.pivot[0], b.pivot[1]] }
    }
    [left, right, mouth]
}

fn piece(l: &crate::v2::Leaf) -> Piece { Piece { subs: crate::v2::subs(&l.shape), rgb: l.rgb(), alpha: l.alpha as f32, line: l.line.map(|w| w as f32), evenodd: l.evenodd() } }

impl Rigged {
    /// What an FX layer's shapes go with in a motion at a frame, the face's own `spots` among them.
    fn moved(&self, motion: &str, frame: f64, spots: &[[f32; 2]; 3]) -> crate::fx::Moved {
        with_spots(self.on.moved(motion, frame).map(|m| m.map(|v| v as f32)), spots)
    }
    fn moved_then(&self, motion: &str, frame: usize, spots: &[[f32; 2]; 3]) -> crate::fx::Moved {
        let mut then = self.freed.lock().unwrap_or_else(|e| e.into_inner());
        if then.0 != motion { *then = (motion.into(), HashMap::new()) }
        with_spots(*then.1.entry(frame).or_insert_with(|| self.on.moved(motion, frame as f64).map(|m| m.map(|v| v as f32))), spots)
    }

    fn bent(&self, motion: &str, frame: usize) -> Arc<Bent> {
        let mut last = self.last.lock().unwrap_or_else(|e| e.into_inner());
        if let Some((_, _, b)) = last.iter().find(|(m, f, _)| m == motion && *f == frame) {
            return b.clone();
        }
        let f = self.on.frame(motion, frame as f64);
        let bit = |l: &crate::v2::Leaf| match l.item() {
            Some((on, over)) => Some(Bit::Item([Place::Torso, Place::Left, Place::Right, Place::Both][on.min(3)], over, l.alpha as f32)),
            None => Some(piece(l)).filter(|p| !p.subs.is_empty()).map(Bit::Piece),
        };
        let b = Arc::new(Bent { runs: f.runs.map(|r| r.iter().filter_map(bit).collect()), at: f.at.map(|m| m.map(|v| v as f32)), held: f.held.map(|v| v as f32) });
        if last.len() == KEPT { last.remove(0); }
        last.push((motion.into(), frame, b.clone()));
        b
    }
}

/// Where a layer of the scene is drawn on a worn body.
#[derive(Clone, Copy, PartialEq, Debug)]
pub(crate) enum Place { Head, Face, Chest, /** carried: on the back, in a hand, in both */ Torso, Left, Right, Both, /** in both, by the left hand's grip */ BothLeft }

/// What the engine draws of a scene when a body is worn: a place for every layer (None: the body has it), and how many
/// of the layers, from the back, lie behind the body.
pub(crate) struct Live { pub(crate) places: Vec<Option<Place>>, behind: usize, /** the layers up to the face's own, from the back */ face: usize, /** the eyes and the mouth on it */ spots: [[f32; 2]; 3], skin: [f32; 3], carried: HashMap<usize, Carried> }
/// What the avatar carries, a layer of it (its number, front to back): whose arms' moving hides it (Bent::held), whether it is over its
/// bone's parts, and the bone whose moves the body makes itself.
pub(crate) struct Carried { held: Option<usize>, over: bool, by: Option<String> }

impl Live {
    pub(crate) fn of(scene: &Scene, held: &Held, body: &WornBody) -> Live {
        let mut carried = HashMap::new();
        let places: Vec<Option<Place>> = scene.layers.iter().enumerate().map(|(n, l)| {
            let item = &scene.items[l.item_index];
            if CARRIED_SLOTS.contains(&item.slot.as_str()) {
                // (a baked body has them drawn; an arm's front copies are the body's to make)
                if l.spec.name.contains("~arm") { return None }
                let grip = &body.rigged.as_ref()?.on.kit.grip_left;
                let alias = l.spec.alias.as_deref();
                let held = if alias.is_some() && (alias == Some(&held.lr) || alias == held.all.as_deref()) { Some(2) }
                    else if alias == Some(&held.r) { Some(1) } else if alias.is_some() && alias == held.l.as_deref() { Some(0) } else { None };
                let (mut bone, mut by, mut on) = (Some(&l.spec.bone), None, Place::Torso);
                while let Some(b) = bone {
                    if by.is_none() && (BY_BODY.contains(&b.as_str()) || held == Some(2) && b.starts_with("prop")) { by = Some(b.clone()) }
                    if on == Place::Torso { on = match b.as_str() { "forearm_L" | "upperarm_L" => Place::Left, "forearm_R" | "upperarm_R" => Place::Right, _ => on } }
                    bone = item.bones.get(b).and_then(|b| b.parent.as_ref());
                }
                carried.insert(n, Carried { held, over: l.spec.band >= BODY_BAND, by });
                return Some(if held != Some(2) { on } else if grip.contains(&item.item) { Place::BothLeft } else { Place::Both });
            }
            let mut bone = Some(if l.spec.skinned { l.spec.skin_bones.first().unwrap_or(&l.spec.bone) } else { &l.spec.bone });
            let mut on_head = false;
            while let Some(b) = bone {
                on_head |= b == "head";
                bone = item.bones.get(b).and_then(|b| b.parent.as_ref());
            }
            let slot = item.slot.as_str();
            match (LIVE_SLOTS.contains(&slot), on_head) {
                (true, true) => Some(if TURNING.contains(&slot) { Place::Face } else { Place::Head }),
                (true, false) => Some(Place::Chest),
                (false, _) => (slot == "base" && on_head).then_some(Place::Head),
            }
        }).collect();
        let base = scene.layers.iter().rposition(|l| scene.items[l.item_index].slot == "base" && l.spec.name == "body");
        let skin = base.and_then(|i| scene.layers[i].spec.paths.iter().find_map(|p| p.fill)).unwrap_or([1.0; 3]);
        // (the layers are front to back)
        let face = scene.layers.iter().filter(|l| l.spec.band <= FACE_BAND).count();
        Live { face, behind: base.map_or(0, |i| places.len() - 1 - i), places, spots: spots(scene), skin, carried }
    }
}

/// A body worn at a moment, to draw.
pub(crate) struct Worn<'a> { pub(crate) body: &'a WornBody, pub(crate) live: &'a Live, pub(crate) shown: Option<(&'a str, f64)>, /** the motion, the frame and the share of the effects round it */ pub(crate) effects: Option<(&'a str, f64, f64)>, /** the clock what goes round by itself goes by */ pub(crate) now: f64, pub(crate) fx: &'a crate::fx::Showing, /** their light laid plainly */ pub(crate) simple_fx: bool }

impl Worn<'_> {
    /// Of a layer the avatar carries: how much of it shows (none: as the layer says), and its bones' moves to be undone.
    pub(crate) fn carried(&self, layer: usize, bones: &HashMap<String, Mat>, root: &Mat) -> Option<(Option<f32>, Mat)> {
        let c = self.live.carried.get(&layer)?;
        let shows = c.held.and_then(|h| { let (name, _, f) = self.body.frame(self.shown); Some(self.body.rigged.as_ref()?.bent(name, f).held[h] * 100.0) });
        Some((shows, mul(root, &inv(c.by.as_ref().and_then(|b| bones.get(b)).unwrap_or(&crate::geom::IDENTITY)))))
    }
}

/// The body's shapes with the engine's own (`live`: each with its layer's number from the back and its place) among
/// them. `on`: the studio's canvas, moved as the acting moves the whole avatar (the breath, a lean), onto the pixels.
pub(crate) fn compose<'a>(worn: &Worn<'a>, live: Vec<(usize, Place, Shape<'a>)>, on: &Mat) -> Vec<Shape<'a>> {
    let body = worn.body;
    let (name, motion, frame) = body.frame(worn.shown);
    let lab = mul(on, &body.to_canvas);
    let put = |p: &Piece, m: &Mat| {
        // (the points alone: a line keeps its width)
        let put = |v: &[f32; 6]| std::array::from_fn(|k| { let (x, y, o) = (v[k & !1], v[k | 1], k & 1); m[o] * x + m[2 + o] * y + m[4 + o] });
        let rgb = p.rgb.unwrap_or(worn.live.skin);
        Shape {
            subs: p.subs.iter().map(|(q, closed)| (Cow::Owned(q.iter().map(put).collect()), *closed)).collect(),
            transform: lab,
            fill: p.line.is_none().then_some((rgb, p.alpha, p.evenodd)),
            shade: None,
            stroke: p.line.map(|width| (rgb, p.alpha, Line { width, cap: "butt".into(), join: "round".into() })),
            lit: false,
        }
    };
    let off = inv(on);
    let own = worn.effects.zip(body.rigged.as_ref()).map(|((of, f, share), r)| (r.on.fx(of), f, share as f32, move |then: Option<usize>| match then {
        Some(then) => r.moved_then(of, then, &worn.live.spots),
        None => r.moved(of, f, &worn.live.spots),
    }));
    // (the app's own go with what is played now, let go of or not)
    let theirs = |_| body.rigged.as_ref().map_or([crate::geom::IDENTITY; 7], |r| r.moved(name, frame as f64, &worn.live.spots));
    // (the motion's own, then the app's over it)
    let fx = |place| {
        let mut out: Vec<Shape> = own.iter().flat_map(|(layers, at, share, moved)| layers.iter().filter(|l| l.0 == place).flat_map(|l| l.1.shapes(*at / body.fps, &lab, moved, *share))).collect();
        out.extend(crate::fx::at_place(worn.fx, place, worn.now, &lab, &theirs));
        if worn.simple_fx { out.iter_mut().for_each(|s| s.lit = false) }
        out
    };
    let mut out;
    match &body.rigged {
        None => {
            let pose = &motion.frames[frame];
            let own = |i: &usize| { let (outline, m) = &body.shapes[*i]; put(&body.outlines[*outline], m) };
            let places = pose.at.map(|m| mul(&mul(&lab, &m), &off));
            out = [fx(FxPlace::Back), fx(FxPlace::Body)].concat();
            out.extend(pose.shapes[..pose.back].iter().map(own));
            let mut front = Vec::new();
            for (layer, place, mut s) in live {
                let Some(m) = places.get(place as usize) else { continue };
                s.transform = mul(m, &s.transform);
                if layer < worn.live.behind { out.push(s) } else { front.push(s) }
            }
            out.extend(pose.shapes[pose.back..pose.head].iter().map(own));
            out.extend(front);
            out.extend(fx(FxPlace::Face));
            out.extend(pose.shapes[pose.head..].iter().map(own));
            out.extend(fx(FxPlace::Front));
        }
        Some(r) => {
            let b = r.bent(name, frame);
            let places = b.at.map(|m| mul(&mul(&lab, &m), &off));
            let (mut back, mut front, mut carried, mut over_face) = (Vec::new(), Vec::new(), Vec::new(), 0);
            for (layer, place, mut s) in live {
                s.transform = mul(&places[place as usize], &s.transform);
                match worn.live.carried.get(&(worn.live.places.len() - 1 - layer)) {
                    Some(c) => carried.push((if place == Place::BothLeft { Place::Both } else { place }, c.over, s)),
                    None if layer < worn.live.behind => back.push(s),
                    None => { front.push(s); if layer < worn.live.face { over_face = front.len() } }
                }
            }
            // (what goes round by itself: the ends of its lines are round)
            let rounded = |l: Vec<crate::v2::Leaf>, share: f32| l.iter().map(piece).filter(|p| !p.subs.is_empty()).map(|p| {
                let mut s = put(&Piece { alpha: p.alpha * share, ..p }, &crate::geom::IDENTITY);
                if let Some(l) = &mut s.stroke { l.2.cap = "round".into() }
                s
            }).collect::<Vec<_>>();
            let [under, over] = r.on.round(worn.now * body.fps).unwrap_or_default().map(|l| rounded(l, 1.0));
            let [behind, before] = worn.effects.map_or_else(Default::default, |(m, f, share)| r.on.effects(m, f).map(|l| rounded(l, share as f32)));
            let bits = |run: &[Bit]| run.iter().flat_map(|x| match x {
                Bit::Piece(p) => vec![put(p, &crate::geom::IDENTITY)],
                Bit::Item(on, over, shows) => carried.iter().filter(|c| (c.0, c.1) == (*on, *over)).map(|(_, _, s)| {
                    let mut s = s.clone();
                    if let Some(f) = &mut s.fill { f.1 *= shows }
                    if let Some(l) = &mut s.stroke { l.1 *= shows }
                    s
                }).collect(),
            }).collect::<Vec<_>>();
            front.splice(over_face..over_face, fx(FxPlace::Face));
            let on_back = b.runs[0].iter().rposition(|x| matches!(x, Bit::Item(Place::Torso, false, _))).map_or(0, |i| i + 1);
            out = fx(FxPlace::Back);
            out.extend(behind);
            out.extend(bits(&b.runs[0][..on_back]));
            out.extend(fx(FxPlace::Body));
            out.extend(bits(&b.runs[0][on_back..]));
            out.extend(back);
            out.extend(bits(&b.runs[1]));
            out.extend(under);
            out.extend(front);
            out.extend(bits(&b.runs[2]));
            out.extend(over);
            out.extend(before);
            out.extend(fx(FxPlace::Front));
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Two motions of 61 frames whose head goes as far aside as the frame.
    fn body() -> WornBody {
        let frame = |x: usize| serde_json::json!({"s": [0], "back": 0, "head": 1, "at": vec![[1, 0, 0, 1, x, 0]; 3]});
        let motion = serde_json::json!({"face": null, "frames": (0..61).map(frame).collect::<Vec<_>>()});
        let file = serde_json::json!({"format": "avatar-v2-body", "version": 1, "fps": 30, "xform": [1, 0, 0, 1, 0, 0],
            "motions": {"st_wave": motion, "auto_smile": motion},
            "shapes": [[0, 1, 0, 0, 1, 0, 0]],
            "outlines": [{"p": [[[0, 0, 0, 0, 0, 0, 900, 0, 0, 0, 0, 0, 0, 900, 0, 0, 0, 0], true]], "c": "skin", "o": 1, "w": null, "e": false}]});
        WornBody::from_json(file.to_string().as_bytes()).unwrap()
    }

    fn plan(origin: f64, gestures: serde_json::Value) -> Performance {
        let p = serde_json::json!({"formatVersion": crate::performance::PERFORMANCE_FORMAT, "duration": 20.0, "layers": {}, "alive": [],
                                   "gestures": gestures, "marks": [], "effects": [], "lines": []});
        Performance::from_json(p.to_string().as_bytes()).unwrap().starting_at(origin).unwrap()
    }

    /// How far the shown frame jumps between any two frames of the clock, a motion's two ends taken as one rest.
    fn jump(b: &WornBody, spans: &[Span], from: f64, to: f64) -> f64 {
        let far = |s: Option<(&str, f64)>| s.map_or((String::new(), 0.0), |(m, f)| (m.to_string(), f.min(60.0 - f)));
        let shown: Vec<_> = (0..((to - from) * 30.0) as usize).map(|k| far(b.at(spans, from + k as f64 / 30.0 + 1e-6))).collect();
        shown.windows(2).map(|w| if w[0].0 == w[1].0 { (w[0].1 - w[1].1).abs() } else { w[0].1 + w[1].1 }).fold(0.0, f64::max)
    }

    /// Two avatars in the same clothes, each in a motion of its own: neither's frame is bent again as the other's is drawn.
    #[test]
    fn a_frame_bent_is_kept_while_others_in_the_same_clothes_are_drawn() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/out/worn/v2");
        let read = |f: &str| std::fs::read(dir.join(f)).expect("no fixtures: run engine/scripts/fixtures.sh");
        let kit = Arc::new(Kit::from_json(&read("kit.json")).unwrap());
        let worn = WornBody::wearing(&kit, &[&read("items/setup017.json")]).unwrap();
        let r = worn.rigged.as_ref().unwrap();
        let (one, other) = (r.bent("squat", 17), r.bent("lunge", 20));
        assert!(Arc::ptr_eq(&one, &r.bent("squat", 17)) && Arc::ptr_eq(&other, &r.bent("lunge", 20)));
        for f in 0..2 * KEPT { r.bent("squat", f); }
        assert_eq!(r.last.lock().unwrap().len(), KEPT);
    }

    #[test]
    fn a_gesture_begun_while_another_plays_lets_go_of_it_first() {
        let b = body();
        let p = plan(100.0, serde_json::json!([{"start": 1.0, "name": "wave"}, {"start": 1.7, "name": "smile"}, {"start": 1.9, "name": "wave"}, {"start": 8.0, "name": "chest"}]));
        let s = b.spans(&p, None);
        assert_eq!(b.at(&s, 100.9), None);
        assert_eq!(b.at(&s, 101.5), Some(("st_wave", 15.0)));
        // (the smile was still waiting when the second wave was asked: it is not played)
        assert_eq!(s.iter().map(|s| (s.motion.as_str(), s.from.is_some())).collect::<Vec<_>>(), [("st_wave", false), ("st_wave", true), ("st_wave", false)]);
        assert!((s[1].start - 101.7).abs() < 1e-9 && s[2].start == s[1].end);
        assert!(jump(&b, &s, 100.0, 110.0) < 3.0, "{}", jump(&b, &s, 100.0, 110.0));
        assert_eq!(b.at(&s, 109.0), None); // (a gesture the body has no motion of leaves it at rest)
    }

    #[test]
    fn a_plan_taken_up_midway_goes_on_from_what_is_shown() {
        let b = body();
        let same = plan(100.0, serde_json::json!([{"start": 1.0, "name": "wave"}]));
        assert_eq!(b.at(&b.spans(&same, Some((101.5, "st_wave", 15.0))), 101.5).unwrap().1.round(), 15.0);
        let gone = plan(101.5, serde_json::json!([{"start": 0.1, "name": "smile"}]));
        let s = b.spans(&gone, Some((101.5, "st_wave", 25.0)));
        assert_eq!(b.at(&s, 101.5), Some(("st_wave", 25.0)));
        assert_eq!((s[1].motion.as_str(), s[1].start), ("auto_smile", s[0].end));
        assert!(jump(&b, &s, 101.5, 105.0) < 3.0);
        // a gesture the new plan began long before is not begun again
        let old = plan(100.0, serde_json::json!([{"start": 0.5, "name": "smile"}]));
        assert_eq!(b.spans(&old, Some((101.5, "st_wave", 25.0))).len(), 1);
    }

    #[test]
    fn a_motion_ends_early_at_its_until() {
        let b = body();
        let s = b.spans(&plan(0.0, serde_json::json!([{"start": 1.0, "name": "wave", "whole": true, "until": 2.0}])), None);
        assert_eq!((s.len(), s[1].from), (2, Some(30.0)));
        assert!(jump(&b, &s, 0.0, 5.0) < 3.0);
    }

    #[test]
    fn a_wrong_file_is_refused() {
        let good = serde_json::json!({"format": "avatar-v2-body", "version": 1, "fps": 30, "xform": [1, 0, 0, 1, 0, 0], "outlines": [], "shapes": [],
            "motions": {"a": {"face": null, "frames": vec![serde_json::json!({"s": [], "back": 0, "head": 0, "at": vec![[1, 0, 0, 1, 0, 0]; 3]}); 2]}}});
        let read = |v: &serde_json::Value| WornBody::from_json(v.to_string().as_bytes()).is_ok();
        assert!(read(&good));
        for (at, bad) in [("/format", serde_json::json!("x")), ("/version", 2.into()), ("/fps", 0.into()), ("/xform", serde_json::json!([0, 0, 0, 0, 0, 0])),
                          ("/motions", serde_json::json!({})), ("/motions/a/frames/0/s", serde_json::json!([0])), ("/motions/a/frames/0/head", 1.into()),
                          ("/motions/a/frames", serde_json::json!([])), ("/motions/a/face", serde_json::json!(["x", -1])),
                          ("/shapes", serde_json::json!([[0, 1, 0, 0, 1, 0, 0]])),
                          ("/outlines", serde_json::json!([{"p": [[[1, 2], true]], "c": "skin", "o": 1, "w": null, "e": false}])),
                          ("/outlines", serde_json::json!([{"p": [], "c": "red", "o": 1, "w": null, "e": false}]))] {
            let mut v = good.clone();
            *v.pointer_mut(at).unwrap() = bad;
            assert!(!read(&v), "{at}");
        }
    }
}
