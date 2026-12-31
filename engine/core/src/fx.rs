//! An FX layer: a picture of its own that moves, laid behind, among or over the avatar (an aurora, flames). It is data
//! alone: outlines, how they are painted, and where they are every few frames; the engine puts in what lies between and
//! knows of no effect by name, so a new one needs no new engine.
//!
//! The file (`avatar-fx`), in the stage of the studio (200 x 280), its numbers whole:
//!   paints: "#rrggbb", or {"g": "l" | "r", "at": the gradient's own space in the outline's box, "s": [[0..1, "#rrggbb", opacity], ...]}
//!     l: from (0, 0) to (1, 0); r: the circle of 1 round (0, 0). `at` is a matrix [a b c d e f] onto the box (0..1 both ways)
//!   shapes, back to front: {"p": paint, "k": a key every `step` frames, "b"?: an outline that is moved, "n"?: the points of
//!     each of its rings, "w"?: a line of this width, not filled and not closed, "on"?: what it goes with (not said: it stays on the stage):
//!     "head" | "body" | "handL" | "handR" (the left of the picture, the right), drawn where that is at rest, or "eyeL" | "eyeR" |
//!     "mouth", drawn round (0, 0), which is put on the middle of the face's own; "c"?: [x, y], the point of it that goes there, the
//!     shape neither turned nor led otherwise; "f"?: the frame from which on it is let go of (with "c"; a motion's own layers alone), "lit"?: true, light: it adds to the lit ones next to it (draw.rs)}
//!   a key: 0 (not shown), or what each number is more than in the last key shown:
//!     with "b": [x, y (1/10), across, down (1/100), degrees (1/10), opacity (1/100)]; the outline is in units, its numbers as they are
//!     without: [opacity (1/100), then the points, 6 numbers each (x y, the handle in, the handle out), 1/10]
//!     with "m": true: [x, y (1/10), across, down (1/1000), degrees (1/10), opacity (1/100), then the points], both: an outline that
//!     changes and is moved (a gradient lies in the outline's box before it is turned)
use crate::catalog::hex_rgb;
use crate::draw::{Line, Shade, Shape};
use crate::geom::{apply, mul, rotate, scale, translate, Mat, IDENTITY};
use crate::EngineError;
use serde::Deserialize;
use std::borrow::Cow;

pub const FX_FORMAT: u32 = 1;
/// The layers an avatar may have at once.
pub const MAX_FX: usize = 2;
/// More than a layer may hold: a broken file asks for no endless drawing.
const MOST_FRAMES: usize = 900;
const MOST_SHAPES: usize = 1024;
const MOST_POINTS: usize = 256;
const FARTHEST: i64 = 1_000_000;

/// What a shape may go with, and where each of them is: from where it rests (an eye, the mouth: from (0, 0)).
pub(crate) const BONES: [&str; 7] = ["head", "body", "handL", "handR", "eyeL", "eyeR", "mouth"];
pub(crate) type Moved = [Mat; BONES.len()];

/// Where a layer lies.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FxPlace {
    /// behind everything
    Back,
    /// over what is on the back, under the body
    Body,
    /// over the face (and a hood that frames it), under glasses and hats
    Face,
    /// over everything
    Front,
}

#[derive(Deserialize)]
struct FileJson { format: String, version: u32, fps: f64, frames: usize, step: usize, paints: Vec<PaintJson>, shapes: Vec<ShapeJson> }
#[derive(Deserialize)]
#[serde(untagged)]
enum PaintJson { Flat(String), Shade { g: String, at: Mat, s: Vec<(f32, String, f32)> } }
#[derive(Deserialize)]
struct ShapeJson { p: usize, k: Vec<KeyJson>, b: Option<Vec<f32>>, n: Option<Vec<usize>>, w: Option<f32>, on: Option<String>, c: Option<[f32; 2]>, f: Option<usize>, #[serde(default)] m: bool, #[serde(default)] lit: bool }
#[derive(Deserialize)]
#[serde(untagged)]
enum KeyJson { Not(u8), At(Vec<i64>) }

enum Paint { Flat([f32; 3]), Shade { radial: bool, at: Mat, stops: Vec<(f32, [f32; 3], f32)> } }
struct Moving { paint: usize, base: Option<Vec<[f32; 6]>>, rings: Vec<usize>, /** its keys hold where it is put, and its points too */ placed: bool, line: Option<f32>, lit: bool, /** which of the moved bones it goes with */ on: Option<usize>, /** the point of it that alone goes there */ point: Option<[f32; 2]>, /** the frame it is let go of at */ freed: Option<usize>, keys: Vec<Option<Vec<f32>>> }

/// A layer read and checked, to be shared by the avatars that show it.
pub struct Fx { fps: f64, frames: usize, step: usize, paints: Vec<Paint>, shapes: Vec<Moving> }

fn wrong<T: std::fmt::Display>(why: T) -> EngineError { EngineError::Format(format!("an FX layer: {why}")) }

fn hex(s: &str) -> Option<[f32; 3]> {
    (s.len() == 7 && s.starts_with('#') && s[1..].bytes().all(|b| b.is_ascii_hexdigit())).then(|| hex_rgb(s))
}

impl Fx {
    pub fn from_json(bytes: &[u8]) -> Result<Fx, EngineError> {
        Fx::of(serde_json::from_slice(bytes).map_err(wrong)?)
    }

    /// The layers a motion of the kit has of its own (`fx`: [{"place", "layer": an `avatar-fx`}]). One this engine cannot read
    /// is left out: a newer studio's takes neither the motion nor the rest of the kit with it.
    pub(crate) fn of_motion(told: Vec<serde_json::Value>) -> Vec<(FxPlace, Fx)> {
        #[derive(Deserialize)]
        struct Told { place: String, layer: FileJson }
        told.into_iter().filter_map(|v| {
            let t: Told = serde_json::from_value(v).ok()?;
            let place = match &*t.place { "back" => FxPlace::Back, "body" => FxPlace::Body, "face" => FxPlace::Face, "front" => FxPlace::Front, _ => return None };
            Some((place, Fx::of(t.layer).ok()?))
        }).take(MAX_FX).collect()
    }

    fn of(f: FileJson) -> Result<Fx, EngineError> {
        let bad = wrong::<String>;
        if f.format != "avatar-fx" || f.version != FX_FORMAT {
            return Err(bad(format!("{} version {} (this engine reads avatar-fx {FX_FORMAT})", f.format, f.version)));
        }
        if !(f.fps.is_finite() && f.fps > 0.0) || f.step == 0 || f.frames == 0 || f.frames > MOST_FRAMES || f.shapes.len() > MOST_SHAPES {
            return Err(bad("its fps, its length or how many shapes".into()));
        }
        let paints = f.paints.into_iter().map(|p| Some(match p {
            PaintJson::Flat(c) => Paint::Flat(hex(&c)?),
            PaintJson::Shade { g, at, s } => {
                let ok = (2..=Shade::MOST).contains(&s.len()) && s.windows(2).all(|w| w[0].0 <= w[1].0)
                    && s.iter().all(|(o, _, a)| (0.0..=1.0).contains(o) && (0.0..=1.0).contains(a))
                    && at.iter().all(|v| v.abs() <= 100.0) && (at[0] * at[3] - at[1] * at[2]).abs() > 1e-4 && (g == "l" || g == "r");
                if !ok { return None }
                Paint::Shade { radial: g == "r", at, stops: s.into_iter().map(|(o, c, a)| Some((o, hex(&c)?, a))).collect::<Option<_>>()? }
            }
        })).collect::<Option<Vec<_>>>().ok_or_else(|| bad("a paint".into()))?;
        let keys = f.frames.div_ceil(f.step) + 1;
        let shapes = f.shapes.into_iter().enumerate().map(|(i, s)| {
            let bad = |why: &str| bad(format!("shape {i}: {why}"));
            let paint = paints.get(s.p).ok_or_else(|| bad("its paint"))?;
            if s.w.is_some_and(|w| !(w > 0.0 && w <= 100.0) || matches!(paint, Paint::Shade { .. })) { return Err(bad("its line")) }
            if s.k.len() != keys { return Err(bad("its keys")) }
            let on = match s.on.as_deref() { None => None, Some(n) => Some(BONES.iter().position(|b| *b == n).ok_or_else(|| bad("what it is on"))?) };
            if s.c.is_some_and(|c| !c.iter().all(|v| v.abs() <= 1000.0)) || s.f.is_some_and(|f| f > MOST_FRAMES) { return Err(bad("its point")) }
            let base = match s.b {
                Some(b) if b.len() % 6 != 0 || b.iter().any(|v| !(v.abs() <= 1000.0)) => return Err(bad("its outline")),
                b => b.map(|b| b.chunks(6).map(|c| std::array::from_fn(|k| c[k])).collect::<Vec<[f32; 6]>>()),
            };
            let shown = s.k.iter().find_map(|k| match k { KeyJson::At(v) => Some(v.len()), KeyJson::Not(_) => None });
            let head = if base.is_some() || s.m { 6 } else { 1 };
            let points = base.as_ref().map_or(shown.unwrap_or(head).saturating_sub(head) / 6, Vec::len);
            let numbers = if base.is_some() { 6 } else { head + points * 6 };
            let rings = s.n.unwrap_or_else(|| vec![points]);
            if points > MOST_POINTS || rings.len() > points.max(1) || rings.iter().try_fold(0usize, |a, n| a.checked_add(*n)) != Some(points) { return Err(bad("its points")) }
            let mut last = vec![0i64; numbers];
            let keys = s.k.into_iter().map(|k| match k {
                KeyJson::Not(0) => Ok(None),
                KeyJson::Not(_) => Err(bad("a key")),
                KeyJson::At(v) => {
                    if v.len() != numbers { return Err(bad("a key's numbers")) }
                    for (l, d) in last.iter_mut().zip(&v) {
                        *l = l.saturating_add(*d);
                        if l.abs() > FARTHEST { return Err(bad("a key too far off")) }
                    }
                    let size = if s.m { 0.001 } else { 0.01 };
                    let unit = |n: usize| if n >= head { 0.1 } else if head == 6 { [0.1, 0.1, size, size, 0.1, 0.01][n] } else { 0.01 };
                    Ok(Some(last.iter().enumerate().map(|(n, v)| (*v as f64 * unit(n)) as f32).collect()))
                }
            }).collect::<Result<_, _>>()?;
            Ok(Moving { paint: s.p, base, rings, placed: head == 6, line: s.w, lit: s.lit, on, point: s.c, freed: s.f, keys })
        }).collect::<Result<_, EngineError>>()?;
        Ok(Fx { fps: f.fps, frames: f.frames, step: f.step, paints, shapes })
    }

    /// s it lasts
    pub fn duration(&self) -> f64 { self.frames as f64 / self.fps }

    /// Its shapes `seconds` after its start (none before it and after its end), the stage put on the canvas by `on`.
    /// `moved`: what they go with, now or at a frame of the layer. `share`: how much of it shows.
    pub(crate) fn shapes(&self, seconds: f64, on: &Mat, moved: &dyn Fn(Option<usize>) -> Moved, share: f32) -> Vec<Shape<'static>> {
        let f = seconds * self.fps;
        if !(f >= 0.0 && f < self.frames as f64) { return vec![] }
        let (at, part) = ((f / self.step as f64) as usize, (f / self.step as f64).fract() as f32);
        let now = if self.shapes.iter().any(|s| s.on.is_some()) { moved(None) } else { [IDENTITY; BONES.len()] };
        self.shapes.iter().filter_map(|s| {
            let a = s.keys[at].as_ref()?;
            // (the last key before it is gone holds)
            let b = s.keys.get(at + 1).and_then(Option::as_ref).unwrap_or(a);
            let v = |n: usize| a[n] + (b[n] - a[n]) * part;
            let on = &s.on.map_or(*on, |b| {
                let m = s.freed.map_or(now, |f| moved(Some(f)))[b];
                mul(on, &s.point.map_or(m, |[x, y]| { let to = apply(&m, x, y); translate(to[0] - x, to[1] - y) }))
            });
            let head = if s.placed { 6 } else { 1 };
            let points = s.base.as_ref().map_or_else(|| Cow::Owned((0..(a.len() - head) / 6).map(|q| std::array::from_fn(|k| v(head + q * 6 + k))).collect()), Cow::Borrowed);
            let (alpha, transform) = if s.placed { (v(5), mul(on, &mul(&mul(&translate(v(0), v(1)), &rotate(v(4))), &scale(v(2), v(3))))) } else { (v(0), *on) };
            let alpha = alpha * share;
            if alpha <= 0.0 { return None }
            let (rgb, shade) = match &self.paints[s.paint] {
                Paint::Flat(c) => (*c, None),
                Paint::Shade { radial, at, stops } => (stops[0].1, Some(Shade { radial: *radial, at: mul(&boxed(&points, &s.rings)?, at), stops: stops.clone() })),
            };
            let mut from = 0;
            let subs = s.rings.iter().map(|n| { from += n; (Cow::Owned(points[from - n..from].to_vec()), s.line.is_none()) }).collect();
            Some(Shape { subs, transform, shade, lit: s.lit, fill: s.line.is_none().then_some((rgb, alpha, false)),
                         stroke: s.line.map(|width| (rgb, alpha, Line { width, cap: "round".into(), join: "round".into() })) })
        }).collect()
    }
}

/// The box round closed outlines (their curves, not their handles: as a browser's objectBoundingBox): 0..1 onto it. None: flat.
fn boxed(points: &[[f32; 6]], rings: &[usize]) -> Option<Mat> {
    let (mut lo, mut hi, mut from) = ([f32::MAX; 2], [f32::MIN; 2], 0);
    for n in rings {
        let ring = &points[from..from + n];
        from += n;
        for (i, p) in ring.iter().enumerate() {
            let q = &ring[(i + 1) % n];
            for k in 0..2 {
                let c = [p[k], p[4 + k], q[2 + k], q[k]];
                let at = |t: f32| { let u = 1.0 - t; u * u * u * c[0] + 3.0 * u * u * t * c[1] + 3.0 * u * t * t * c[2] + t * t * t * c[3] };
                let mut see = |v: f32| { lo[k] = lo[k].min(v); hi[k] = hi[k].max(v) };
                see(c[0]);
                let (a, b, d) = (c[3] - 3.0 * c[2] + 3.0 * c[1] - c[0], 2.0 * (c[2] - 2.0 * c[1] + c[0]), c[1] - c[0]);
                let turns = if a.abs() < 1e-6 { [-d / b, f32::NAN] } else { let r = (b * b - 4.0 * a * d).sqrt(); [(-b + r) / (2.0 * a), (-b - r) / (2.0 * a)] };
                for t in turns { if t > 0.0 && t < 1.0 { see(at(t)) } }
            }
        }
    }
    let [w, h] = [hi[0] - lo[0], hi[1] - lo[1]];
    (w > 1e-3 && h > 1e-3).then(|| [w, 0.0, 0.0, h, lo[0], lo[1]])
}

/// The layers shown, each with its place and the moment (s, of the app's clock) it began.
pub(crate) type Showing = Vec<(std::sync::Arc<Fx>, FxPlace, f64)>;

pub(crate) fn at_place(layers: &Showing, place: FxPlace, now: f64, on: &Mat, moved: &dyn Fn(Option<usize>) -> Moved) -> Vec<Shape<'static>> {
    layers.iter().filter(|l| l.1 == place).flat_map(|(fx, _, start)| fx.shapes(now - start, on, moved, 1.0)).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn file(change: impl Fn(&mut serde_json::Value)) -> Result<Fx, EngineError> {
        let mut v = serde_json::json!({"format": "avatar-fx", "version": 1, "fps": 30.0, "frames": 4, "step": 2,
            "paints": ["#ff0000", {"g": "l", "at": [0, 1, 1, 0, 0, 0], "s": [[0, "#ff0000", 0], [1, "#0000ff", 1]]}],
            "shapes": [{"p": 0, "b": [0, -1, 0, -1, 0, -1, 1, 1, 1, 1, 1, 1, -1, 1, -1, 1, -1, 1], "k": [[100, 100, 100, 100, 0, 100], [100, 0, 0, 0, 0, -50], 0]},
                       {"p": 1, "k": [0, [100, 0, 0, 0, 0, 0, 0, 100, 0, 100, 0, 100, 0, 100, 200, 100, 200, 100, 200], [0, 100, 0, 100, 0, 100, 0, 100, 0, 100, 0, 100, 0, 100, 0, 100, 0, 100, 0]]}]});
        change(&mut v);
        Fx::from_json(v.to_string().as_bytes())
    }

    #[test]
    fn between_two_keys_a_shape_is_between_them() {
        let fx = file(|_| {}).unwrap();
        let s = fx.shapes(1.0 / 30.0, &IDENTITY, &|_| [IDENTITY; 7], 1.0);
        assert_eq!(s.len(), 1); // (the other comes at its first key)
        assert!((s[0].transform[4] - 15.0).abs() < 1e-3 && (s[0].fill.unwrap().1 - 0.75).abs() < 1e-3);
        let s = fx.shapes(3.0 / 30.0, &IDENTITY, &|_| [IDENTITY; 7], 1.0);
        assert_eq!(s.len(), 2);
        assert!((s[0].transform[4] - 20.0).abs() < 1e-3); // (gone at the next key: it holds)
        assert!((s[1].subs[0].0[0][0] - 5.0).abs() < 1e-3);
        assert!(fx.shapes(-0.01, &IDENTITY, &|_| [IDENTITY; 7], 1.0).is_empty() && fx.shapes(4.0 / 30.0, &IDENTITY, &|_| [IDENTITY; 7], 1.0).is_empty());
    }

    #[test]
    fn what_goes_with_a_hand_turns_with_it_or_its_point_alone_does_or_is_let_go_of() {
        // (the hand a quarter round (0, 0) and 7 on, and before frame 2 not yet)
        let moved = |f: Option<usize>| -> Moved { let mut m = [IDENTITY; 7]; if f.is_none() { m[2] = [0.0, 1.0, -1.0, 0.0, 7.0, 0.0] } m };
        let at = |more: serde_json::Value| {
            let fx = file(|v| { v["shapes"][0].as_object_mut().unwrap().extend(more.as_object().unwrap().clone()); }).unwrap();
            fx.shapes(0.0, &IDENTITY, &moved, 1.0)[0].transform
        };
        let near = |a: Mat, b: Mat| assert!(a.iter().zip(b).all(|(x, y)| (x - y).abs() < 1e-4), "{a:?} {b:?}");
        near(at(serde_json::json!({"on": "handL"})), [0.0, 1.0, -1.0, 0.0, -3.0, 10.0]);
        near(at(serde_json::json!({"on": "handL", "c": [10, 0]})), [1.0, 0.0, 0.0, 1.0, 7.0, 20.0]);
        near(at(serde_json::json!({"on": "handL", "c": [10, 0], "f": 1})), [1.0, 0.0, 0.0, 1.0, 10.0, 10.0]);
        assert!(file(|v| v["shapes"][0]["on"] = "foot".into()).is_err() && file(|v| v["shapes"][0]["c"] = serde_json::json!([1e9, 0])).is_err());
    }

    #[test]
    fn a_gradient_lies_in_the_box_of_the_curve() {
        // (a circle: its handles stay inside its box; and a bow whose handles go out of it)
        let bow = [[0.0, 0.0, 0.0, 0.0, 0.0, 40.0], [10.0, 0.0, 10.0, 40.0, 10.0, 0.0]];
        let b = boxed(&bow, &[2]).unwrap();
        assert!((b[3] - 30.0).abs() < 1e-3 && (b[0] - 10.0).abs() < 1e-3, "{b:?}");
    }

    #[test]
    fn a_wrong_file_is_refused() {
        for (n, change) in [
            (|v: &mut serde_json::Value| v["version"] = 2.into()) as fn(&mut serde_json::Value),
            |v| v["step"] = 0.into(),
            |v| v["frames"] = 100000.into(),
            |v| v["paints"][0] = "red".into(),
            |v| v["paints"][1]["at"] = serde_json::json!([0, 0, 0, 0, 0, 0]),
            |v| v["paints"][1]["s"][0][0] = 2.into(),
            |v| v["shapes"][0]["p"] = 9.into(),
            |v| v["shapes"][0]["b"] = serde_json::json!([1, 2]),
            |v| v["shapes"][0]["n"] = serde_json::json!([2]),
            |v| v["shapes"][0]["k"] = serde_json::json!([0]),
            |v| v["shapes"][0]["k"][0] = serde_json::json!([1, 2]),
            |v| v["shapes"][0]["k"][0][0] = i64::MAX.into(),
            |v| v["shapes"][1]["w"] = 2.into(),
        ].into_iter().enumerate() {
            assert!(file(change).is_err(), "case {n}");
        }
    }
}
