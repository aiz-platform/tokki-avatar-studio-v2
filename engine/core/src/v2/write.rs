//! The tree (svg.rs) as SVG text, its groups, clips and masks as they are: what the studio's page can draw and take apart.
use super::draw::Drawn;
use super::flat::ITEM;
use super::svg::*;
use std::collections::HashMap;
use std::sync::Arc;

/// Digits after the point: a ten-thousandth of a lab unit is far under a pixel of any drawing.
const DIGITS: f64 = 1e4;

pub struct Writer<'a> { out: String, names: &'a HashMap<Name, Arc<Clip>>, clips: HashMap<usize, usize>, rings: HashMap<usize, usize>, drawn: HashMap<usize, usize>, n: usize }

/// A frame as the page has it with `bodyOnly`: what lies under the engine's back hair, `live:back`, what lies under the head, `live:head`, the rest.
pub fn frame(d: &Drawn) -> String {
    let mut w = Writer { out: String::with_capacity(1 << 16), names: &d.names, clips: HashMap::new(), rings: HashMap::new(), drawn: HashMap::new(), n: 0 };
    w.nodes(&d.runs[0]);
    w.out.push_str("<path data-v2=\"live:back\" d=\"M0 0H1V1Z\"/>");
    w.nodes(&d.runs[1]);
    w.out.push_str("<path data-v2=\"live:head\" d=\"M0 0H1V1Z\"/>");
    w.nodes(&d.runs[2]);
    w.out
}

impl Writer<'_> {
    fn s(&mut self, s: &str) -> &mut Self { self.out.push_str(s); self }
    fn num(&mut self, v: f64) {
        let n = (v * DIGITS).round() as i64;
        if n < 0 { self.out.push('-') }
        let (whole, mut part) = (n.unsigned_abs() / 10_000, n.unsigned_abs() % 10_000);
        let mut buf = [0u8; 20];
        let (mut i, mut w) = (20, whole);
        loop { i -= 1; buf[i] = b'0' + (w % 10) as u8; w /= 10; if w == 0 { break } }
        for b in &buf[i..] { self.out.push(*b as char) }
        if part > 0 {
            self.out.push('.');
            let mut k = 1000;
            while part > 0 { self.out.push((b'0' + (part / k) as u8) as char); part %= k; k /= 10 }
        }
    }
    fn points(&mut self, c: char, ps: &[P]) {
        self.out.push(c);
        for (i, p) in ps.iter().enumerate() { if i > 0 { self.out.push(' ') } self.num(p[0]); self.out.push(' '); self.num(p[1]) }
    }
    fn d(&mut self, d: &[Seg]) {
        self.s(" d=\"");
        for s in d { match s { Seg::M(p) => self.points('M', &[*p]), Seg::L(p) => self.points('L', &[*p]), Seg::Q(a, b) => self.points('Q', &[*a, *b]), Seg::C(a, b, c) => self.points('C', &[*a, *b, *c]), Seg::Z => self.out.push('Z') } }
        self.out.push('"');
    }
    fn place(&mut self, m: &M) {
        if *m == ID { return }
        self.s(" transform=\"matrix(");
        // (its turn and size with two digits more: a point far from the middle moves by them)
        for (i, v) in m.iter().enumerate() { if i > 0 { self.out.push(' ') } if i < 4 { let s = format!("{v:.6}"); self.s(s.trim_end_matches('0').trim_end_matches('.')); } else { self.num(*v) } }
        self.s(")\"");
    }
    fn attr(&mut self, k: &str, v: Option<f64>) { if let Some(v) = v { self.s(" ").s(k).s("=\"").num(v); self.out.push('"') } }
    fn word(&mut self, k: &str, v: Option<&Arc<str>>) { if let Some(v) = v.filter(|v| !v.contains(['"', '<', '&'])) { self.s(" ").s(k).s("=\"").s(v).s("\""); } }
    fn url(&mut self, k: &str, of: &str, n: Option<usize>) { if let Some(n) = n { let n = n.to_string(); self.s(" ").s(k).s("=\"url(#v2-").s(of).s(&n).s(")\""); } }
    fn id(&mut self, of: &str) -> usize { self.n += 1; let n = self.n.to_string(); self.s(" id=\"v2-").s(of).s(&n).s("\""); self.n }

    fn kind(c: &Arc<Clip>) -> &'static str { if c.name.is_empty() { "clip" } else { c.name } }
    fn clip(&mut self, c: &Arc<Clip>) -> usize {
        let key = Arc::as_ptr(c) as usize;
        if let Some(n) = self.clips.get(&key) { return *n }
        let and = c.and.as_ref().map(|a| self.clip(a));
        self.s("<defs><clipPath");
        let n = self.id(Self::kind(c));
        self.url("clip-path", c.and.as_ref().map_or("clip", Self::kind), and);
        self.s(">");
        for (d, m, evenodd) in &c.shapes { self.s("<path"); self.place(m); if *evenodd { self.s(" clip-rule=\"evenodd\""); } self.d(d); self.s("/>"); }
        self.s("</clipPath></defs>");
        self.clips.insert(key, n);
        n
    }
    fn mask(&mut self, m: &Mask) -> usize {
        const BOX: &str = " maskUnits=\"userSpaceOnUse\" x=\"-50\" y=\"-50\" width=\"300\" height=\"380\">";
        // (the body's skin lies in it in every pose: its filter drawn no larger)
        const BODY: &str = " maskUnits=\"userSpaceOnUse\" x=\"0\" y=\"60\" width=\"200\" height=\"200\">";
        match m {
            Mask::Fade(a, b, d) => {
                self.s("<defs><linearGradient gradientUnits=\"userSpaceOnUse\"");
                let g = self.id("fade");
                for (k, v) in [("x1", a[0]), ("y1", a[1]), ("x2", b[0]), ("y2", b[1])] { self.attr(k, Some(v)) }
                self.s("><stop offset=\"0\" stop-color=\"#fff\" stop-opacity=\"0\"/><stop offset=\"1\" stop-color=\"#fff\"/></linearGradient><mask");
                let n = self.id("behind-half-");
                self.s(BOX).s("<path");
                self.url("fill", "fade", Some(g));
                self.d(d);
                self.s("/></mask></defs>");
                n
            }
            Mask::Drawn(nodes) => {
                // (its clips and filters first: written while it is, they would be in it)
                let mut own = Writer { out: String::new(), names: self.names, clips: HashMap::new(), rings: HashMap::new(), drawn: HashMap::new(), n: self.n };
                own.nodes(nodes);
                self.n = own.n;
                self.s("<defs><mask");
                let n = self.id("mask");
                self.s(BODY).s(&own.out).s("</mask></defs>");
                n
            }
        }
    }
    fn grown(&mut self, by: &[f64]) -> usize {
        self.s("<defs><filter");
        let n = self.id("skin-open-");  // (outline_check.py looks for it)
        self.s(" filterUnits=\"userSpaceOnUse\" x=\"0\" y=\"60\" width=\"200\" height=\"200\">");
        for r in by { self.s(if *r < 0.0 { "<feMorphology operator=\"erode\"" } else { "<feMorphology operator=\"dilate\"" }); self.attr("radius", Some(r.abs())); self.s("/>"); }
        self.s("</filter></defs>");
        n
    }

    pub fn nodes(&mut self, nodes: &[Node]) {
        for n in nodes {
            match n {
                Node::Path(p) => {
                    if p.paint.opacity.is_some_and(|o| o <= 0.002) { continue }
                    let q = &p.paint;
                    self.s("<path");
                    self.place(&p.m);
                    self.word("fill", q.fill.as_ref());
                    self.word("data-color", q.name.as_ref());
                    if p.tag.outline { self.s(" data-outline=\"1\""); }
                    if p.tag.band { self.s(" data-band=\"1\""); }
                    self.attr("fill-opacity", q.fill_opacity);
                    self.attr("opacity", q.opacity);
                    self.word("stroke", q.stroke.as_ref());
                    self.attr("stroke-opacity", q.stroke_opacity);
                    self.attr("stroke-width", q.width);
                    if q.round { self.s(" stroke-linecap=\"round\" stroke-linejoin=\"round\""); }
                    if q.evenodd { self.s(" fill-rule=\"evenodd\""); }
                    self.d(&p.d);
                    self.s("/>");
                }
                Node::Group(g) => {
                    if g.what.as_ref().is_some_and(|w| w.starts_with(ITEM)) { self.s("<g"); self.word("data-v2", g.what.as_ref()); self.s("/>"); continue }
                    if g.opacity <= 0.002 || g.kids.is_empty() { continue }
                    let clip = match &g.clip { Some(ClipRef::Here(c)) => Some(c.clone()), Some(ClipRef::Named(n)) => self.names.get(n).cloned(), None => None };
                    let (kind, clip) = (clip.as_ref().map_or("clip", Self::kind), clip.map(|c| self.clip(&c)));
                    let (of, mask) = (if matches!(g.mask.as_deref(), Some(Mask::Fade(..))) { "behind-half-" } else { "mask" }, g.mask.as_ref().map(|m| self.mask(m)));
                    let grow = (!g.grow.is_empty()).then(|| self.grown(&g.grow));
                    self.s("<g");
                    self.word("data-v2", g.what.as_ref());
                    if let Some(m) = &g.mark { self.s(" ").s(m); }
                    self.place(&g.m);
                    self.word("fill", g.fill.as_ref());
                    if g.opacity < 1.0 { self.attr("opacity", Some(g.opacity)) }
                    self.url("clip-path", kind, clip);
                    self.url("mask", of, mask);
                    self.url("filter", "skin-open-", grow);
                    self.s(">");
                    self.nodes(&g.kids);
                    self.s("</g>");
                }
                Node::Ring { of, width, alpha } => {
                    let key = Arc::as_ptr(of) as usize;
                    let n = match self.rings.get(&key) { Some(n) => *n, None => {
                        self.s("<defs><filter");
                        let n = self.id("edge-");  // (outline_check.py looks for it, and for body)
                        self.s(" filterUnits=\"userSpaceOnUse\" x=\"-50\" y=\"-50\" width=\"300\" height=\"380\"><feMorphology in=\"SourceAlpha\" operator=\"dilate\"");
                        self.attr("radius", Some(*width));
                        self.s(" result=\"grown\"/><feComposite in=\"grown\" in2=\"SourceAlpha\" operator=\"out\" result=\"ring\"/><feFlood flood-color=\"#000\"");
                        self.attr("flood-opacity", Some(*alpha));
                        self.s("/><feComposite in2=\"ring\" operator=\"in\"/></filter></defs>");
                        self.rings.insert(key, n);
                        n
                    } };
                    let k = match self.drawn.get(&key) { Some(k) => *k, None => {
                        self.s("<defs><g");
                        let k = self.id("body");
                        self.s(">");
                        self.nodes(of);
                        self.s("</g></defs>");
                        self.drawn.insert(key, k);
                        k
                    } };
                    let k = k.to_string();
                    self.s("<use href=\"#v2-body").s(&k).s("\"");
                    self.url("filter", "edge-", Some(n));
                    self.s("/>");
                }
            }
        }
    }
}
