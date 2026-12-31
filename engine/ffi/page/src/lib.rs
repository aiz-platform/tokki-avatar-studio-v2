//! What the studio's page (tools/pose_rig_lab/page.html) draws by the engine's own rules, as the SVG text the page writes:
//! the effects of a motion. A small wasm of its own, without the avatars the web engine draws.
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
    /// The page's effectsSvg: `head` and `body` are the matrix(..) each bone is moved by from its rest.
    pub fn svg(&self, f: f64, n: f64, front: bool, head: &str, body: &str) -> String { self.inner.svg(f, n, front, head, body) }
}
