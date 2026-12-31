//! The FX layers (fx.rs) over and under a worn avatar.
mod common;
use avatar_engine::{AvatarEngine, Bundle, Fx, FxPlace, V2Kit, WornBody};
use common::{files_of, out_dir, selection};
use std::sync::Arc;

const SIZE: [u32; 2] = [545, 763];

fn layer(name: &str) -> Arc<Fx> {
    let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("tests/fx/{name}.json"));
    Arc::new(Fx::from_json(&std::fs::read(path).unwrap()).unwrap())
}

/// Clothes of parts v2 on an avatar with these of a hat, glasses and something on its back.
fn dressed(with: &[&str]) -> AvatarEngine {
    let read = |p: &str| std::fs::read(out_dir().join(p)).expect("no fixtures: run engine/scripts/fixtures.sh");
    let (mut files, more) = (files_of(out_dir().join("bundle")), files_of(out_dir().join("worn/carried")));
    let [mut manifest, theirs] = [&files, &more].map(|f| serde_json::from_slice::<serde_json::Value>(&f["manifest.json"]).unwrap());
    let items = |m: &serde_json::Value| m["items"].as_object().unwrap().clone();
    let mut look = selection(&common::combo("wind"));
    for (slot, from) in [("headwear", &manifest), ("faceitem", &manifest), ("bditem", &theirs)].into_iter().filter(|(s, _)| with.contains(s)) {
        look.insert(slot.into(), items(from).keys().find_map(|k| k.strip_prefix(&format!("{slot}/"))).unwrap().into());
    }
    for (k, v) in items(&theirs) { manifest["items"][k] = v }
    files.extend(more.into_iter().filter(|(name, _)| name.starts_with("items/")));
    files.insert("manifest.json".into(), manifest.to_string().into_bytes());
    let mut engine = AvatarEngine::new(&Bundle::from_files(&files).unwrap(), &look).unwrap();
    assert!(engine.missing().is_empty(), "{:?}", engine.missing());
    let (kit, top, bottom) = (Arc::new(V2Kit::from_json(&read("worn/v2/kit.json")).unwrap()), read("worn/v2/items/top/top002.json"), read("worn/v2/items/bottom/bottom001.json"));
    engine.wear(Some(Arc::new(WornBody::wearing(&kit, &[&top, &bottom]).unwrap())));
    engine.play_motion("squat", 0.0, 0.0).unwrap();
    engine
}

fn save(name: &str, rgba: &[u8]) {
    let dir = out_dir().join("native");
    std::fs::create_dir_all(&dir).unwrap();
    tiny_skia::Pixmap::from_vec(rgba.to_vec(), tiny_skia::IntSize::from_wh(SIZE[0], SIZE[1]).unwrap()).unwrap().save_png(dir.join(format!("fx__{name}.png"))).unwrap();
}

/// The four places one over the other: behind all; over what is on the back; over the face, under the glasses
/// (once laid over them: a face holds signs, confetti and sweat, that lie over every hat); over everything. The
/// fixtures' hat is a hood, which the catalog lays under the face it frames (630; a hat proper, 730, lies as glasses do).
#[test]
fn a_layer_lies_where_it_is_put() {
    // (bars over the whole stage)
    let bars: Vec<_> = (0..18).map(|i| { let y = 5 + i * 160; let mut k = vec![100, 0, y, 0, y, 0, y]; k.extend([2000, y, 2000, y, 2000, y, 2000, y + 70, 2000, y + 70, 2000, y + 70, 0, y + 70, 0, y + 70, 0, y + 70]);
        serde_json::json!({"p": 0, "k": [k, vec![0; 25]]}) }).collect();
    let bars = serde_json::json!({"format": "avatar-fx", "version": 1, "fps": 30.0, "frames": 60, "step": 60, "paints": ["#ff00c8"], "shapes": bars});
    let fx = Arc::new(Fx::from_json(bars.to_string().as_bytes()).unwrap());
    let seen = |with: &[&str]| {
        let mut engine = dressed(with);
        engine.seek(0.5);
        [FxPlace::Back, FxPlace::Body, FxPlace::Face, FxPlace::Front].map(|place| {
            engine.set_fx(vec![(fx.clone(), place)], 0.0).unwrap();
            let drawn = engine.render(SIZE[0], SIZE[1]).to_vec();
            save(&format!("{place:?}{}", with.concat()), &drawn);
            drawn.chunks(4).filter(|p| p[..3] == [255, 0, 200]).count()
        })
    };
    let (bare, back, hood, glasses) = (seen(&[]), seen(&["bditem"]), seen(&["headwear"]), seen(&["faceitem"]));
    println!("{bare:?} {back:?} {hood:?} {glasses:?}");
    assert!(bare[0] == bare[1] && bare[1] < bare[2] && bare[2] < bare[3], "{bare:?}"); // (the body; a hand before the face)
    assert!(back[0] < bare[0] && back[1] == bare[1], "what is on the back: {back:?}, without it {bare:?}");
    assert!(glasses[2] < bare[2] && glasses[3] == bare[3], "glasses: {glasses:?}, without them {bare:?}");
    assert!(hood[2] == bare[2] && hood[3] == bare[3], "a hood: {hood:?}, without it {bare:?}");
}

#[test]
fn a_layer_is_shown_once_and_two_at_most() {
    let mut engine = dressed(&[]);
    let fire = layer("fire");
    engine.seek(fire.duration());
    let bare = engine.render(SIZE[0], SIZE[1]).to_vec();
    engine.set_fx(vec![(fire.clone(), FxPlace::Front)], 0.0).unwrap();
    assert!(bare == engine.render(SIZE[0], SIZE[1]), "something is left after its end");
    engine.set_fx(vec![(fire.clone(), FxPlace::Front)], fire.duration() - 2.0).unwrap();
    assert!(bare != engine.render(SIZE[0], SIZE[1]));
    let l = || (fire.clone(), FxPlace::Front);
    assert!(engine.set_fx(vec![l(), l(), l()], 0.0).is_err() && engine.set_fx(vec![l()], f64::NAN).is_err());
}

/// Two shapes of light over each other are brighter there and as they are elsewhere, on any background; on a slow device they lie as others do.
#[test]
fn light_adds_up_unless_told_not_to() {
    let square = |x: i32, lit: bool| { let c = |x: i32, y: i32| vec![x, y, x, y, x, y]; let mut k = vec![100]; for (dx, dy) in [(0, 0), (200, 0), (200, 200), (0, 200)] { k.extend(c(x + dx, 100 + dy)) }
        serde_json::json!({"p": 0, "k": [k, vec![0; 25]], "lit": lit}) };
    let fx = |lit: bool| { let v = serde_json::json!({"format": "avatar-fx", "version": 1, "fps": 30.0, "frames": 60, "step": 60, "paints": ["#804020"], "shapes": [square(100, lit), square(200, lit)]});
        Arc::new(Fx::from_json(v.to_string().as_bytes()).unwrap()) };
    let mut engine = dressed(&[]);
    let mut drawn = |lit: bool, simple: bool| {
        engine.seek(0.01);
        engine.set_simple_fx(simple);
        engine.set_fx(vec![(fx(lit), FxPlace::Front)], 0.0).unwrap();
        engine.render(SIZE[0], SIZE[1]).to_vec()
    };
    let (plain, lit, simple) = (drawn(false, false), drawn(true, false), drawn(true, true));
    let count = |rgba: &[u8], c: [u8; 3]| rgba.chunks(4).filter(|p| (0..3).all(|i| p[i].abs_diff(c[i]) < 3)).count();
    let (one, two) = ([128, 64, 32], [255, 128, 64]);
    assert!(plain == simple && count(&plain, two) == 0, "simple is not as plain shapes are");
    assert!(count(&lit, two) > 1000 && count(&lit, one).abs_diff(count(&plain, one) - count(&lit, two)) < 200, "{} {} {}", count(&lit, two), count(&lit, one), count(&plain, one));
}

#[cfg(feature = "gpu")]
#[test]
fn the_gpu_paints_a_layer_as_the_cpu_does() {
    let Ok(gpu) = avatar_engine::gpu::Gpu::new() else { return println!("skipped: no gpu") };
    let mut engine = dressed(&[]);
    engine.set_fx(vec![(layer("aurora"), FxPlace::Back), (layer("fire"), FxPlace::Front)], 0.0).unwrap();
    for f in [20, 37, 60, 96] {
        engine.seek(f as f64 / 30.0);
        let cpu = engine.render(SIZE[0], SIZE[1]).to_vec();
        let rgba = gpu.read(&engine.shapes(SIZE[0], SIZE[1]), SIZE[0], SIZE[1]).unwrap();
        save(&format!("aurora_{f}"), &cpu);
        save(&format!("aurora_{f}_gpu"), &rgba);
        let apart = |d: u8| cpu.chunks(4).zip(rgba.chunks(4)).filter(|(p, q)| (0..4).any(|j| p[j].abs_diff(q[j]) > d)).count() as f64 / (cpu.len() / 4) as f64;
        println!("{f}: over 3: {:.5}, over 40: {:.5}", apart(3), apart(40));
        assert!(apart(3) < 0.06 && apart(40) < 0.003, "{f}: {} {}", apart(3), apart(40)); // (a gradient's shades, measured 0.033; the edges, gpu_render.rs MAX_OFF_CPU)
    }
}

/// `cargo test --release --features gpu --test fx what_a_layer_costs -- --ignored --nocapture`
#[cfg(feature = "gpu")]
#[test]
#[ignore]
fn what_a_layer_costs() {
    let Ok(gpu) = avatar_engine::gpu::Gpu::new() else { return println!("skipped: no gpu") };
    let mut engine = dressed(&[]);
    for set in [vec![], vec!["aurora"], vec!["fire"], vec!["aurora", "fire"]] {
        let place = [FxPlace::Back, FxPlace::Front];
        engine.set_fx(set.iter().enumerate().map(|(i, n)| (layer(n), place[i])).collect(), 0.0).unwrap();
        let mut ms = [0.0; 3];
        for f in 30..90 {
            engine.seek(f as f64 / 30.0);
            engine.shapes(1174, 1644); // (the clothes are bent once a frame: not counted)
            let mut time = |n: usize, run: &mut dyn FnMut()| { let t = std::time::Instant::now(); run(); ms[n] += t.elapsed().as_secs_f64() * 1000.0 / 60.0 };
            time(0, &mut || { engine.shapes(1174, 1644); });
            time(1, &mut || { gpu.read(&engine.shapes(1174, 1644), 1174, 1644).unwrap(); });
            time(2, &mut || { engine.render(1174, 1644); });
        }
        println!("{set:?}: shapes {:.2} ms, gpu with the copy back {:.2} ms, cpu {:.2} ms", ms[0], ms[1], ms[2]);
    }
}

