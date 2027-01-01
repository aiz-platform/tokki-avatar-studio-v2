//! What the studio's page (tools/pose_rig_lab/page.html) draws by the engine's own rules, as SVG text:
//! the clothes on the body and the effects of a motion. A wasm of its own, without the avatars the web engine draws.
use avatar_engine::V2Effects;
use wasm_bindgen::prelude::*;

#[wasm_bindgen]
extern "C" {
    /// The page's object that says where what effects go with is ({ put, to }: page.html effectsSvg).
    pub type Where;
    #[wasm_bindgen(method)]
    fn put(this: &Where, on: &str) -> String;
    #[wasm_bindgen(method)]
    fn to(this: &Where, on: &str, x: f64, y: f64, then: Option<f64>) -> Vec<f64>;
}
struct Page<'a>(&'a Where);
impl avatar_engine::V2Goes for Page<'_> {
    fn put(&self, on: &str) -> String { self.0.put(on) }
    fn to(&self, on: &str, p: [f64; 2], then: Option<f64>) -> [f64; 2] { self.0.to(on, p[0], p[1], then).try_into().unwrap_or(p) }
}

#[wasm_bindgen]
pub struct Effects { inner: V2Effects }

#[wasm_bindgen]
impl Effects {
    #[wasm_bindgen(constructor)]
    pub fn new(json: &str) -> Result<Effects, JsError> {
        V2Effects::from_json(json).map(|inner| Effects { inner }).ok_or_else(|| JsError::new("effects the engine cannot read"))
    }
    /// Whether the app gets them as pictures (`layers`), and no Lottie.
    pub fn ahead(&self) -> bool { self.inner.ahead() }
    /// One layer at frame `f` of `n`.
    pub fn svg(&self, f: f64, n: f64, layer: &str, goes: &Where) -> String { self.inner.svg(f, n, layer, &Page(goes)) }
    /// Those of a motion of `frames` as FX layers for the app, or what is too much for one (JSON).
    pub fn layers(&self, frames: f64) -> String { self.inner.layers(frames) }
}

#[wasm_bindgen]
pub struct Clothes { inner: avatar_engine::V2Page }

#[wasm_bindgen]
impl Clothes {
    #[wasm_bindgen(constructor)]
    pub fn new(kit: &str) -> Result<Clothes, JsError> { Ok(Clothes { inner: avatar_engine::V2Page::new(kit.as_bytes())? }) }
    /// The items' files; `own`: each piece says whose it is.
    pub fn wear(&mut self, items: Vec<String>, own: bool) -> Result<(), JsError> { Ok(self.inner.wear(&items.iter().map(|i| i.as_bytes()).collect::<Vec<_>>(), own)?) }
    pub fn ranged(&mut self, rules: &str) -> Result<(), JsError> { Ok(self.inner.ranged(rules.as_bytes())?) }
    pub fn svg(&mut self, state: &str) -> Result<String, JsError> { Ok(self.inner.svg(state.as_bytes())?) }
    /// Where the last drawing's bones are: six numbers a bone, then each one's angle.
    pub fn at(&self) -> Vec<f64> { self.inner.at() }
    /// How its top's body bends, and where a point of it goes (empty: it does not bend).
    pub fn bend(&self) -> Vec<f64> { self.inner.bend() }
    pub fn bent(&self, x: f64, y: f64) -> Vec<f64> { self.inner.bent(x, y) }
}
