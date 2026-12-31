//! What the studio's page (tools/pose_rig_lab/page.html) draws by the engine's own rules, as SVG text:
//! the clothes on the body and the effects of a motion. A wasm of its own, without the avatars the web engine draws.
use avatar_engine::V2Effects;
use wasm_bindgen::prelude::*;

#[wasm_bindgen]
pub struct Effects { inner: V2Effects }

#[wasm_bindgen]
impl Effects {
    #[wasm_bindgen(constructor)]
    pub fn new(json: &str) -> Result<Effects, JsError> {
        V2Effects::from_json(json).map(|inner| Effects { inner }).ok_or_else(|| JsError::new("effects the engine cannot read"))
    }
    /// One layer at frame `f` of `n`: `head` and `body` are the matrix(..) each bone is moved by from its rest.
    pub fn svg(&self, f: f64, n: f64, front: bool, head: &str, body: &str) -> String { self.inner.svg(f, n, front, head, body) }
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
