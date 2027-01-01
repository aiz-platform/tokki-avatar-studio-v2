//! An outfit of parts v2 worn (worn.rs) against the 리깅 테스트 page: its motions as the page draws them on the same avatar,
//! and an acting on it.
mod common;
use avatar_engine::{performance::Performance, AvatarEngine, Bundle, V2Kit, WornBody};
use common::{background, files_of, off, out_dir, selection};
use std::sync::Arc;

// Measured: 0.0034 (the hand's heart, which the page draws under the hat and the engine, as on a body of parts v1, over
// it), and 0.0064 where confetti falls (the page draws it behind the head, the engine in front as v1's).
const MAX_OFF: f64 = 0.004;
// (and of a barbell half gone: the engine fades each shape, the page the whole, so the bar shows through the plates: 0.0076)
const MAX_OFF_CONFETTI: f64 = 0.008;

fn body(case: &str) -> Arc<WornBody> {
    let path = out_dir().join(format!("worn/{case}.json"));
    Arc::new(WornBody::from_json(&std::fs::read(path).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap())
}

/// The pictures of the page, what they are of and the kit: the fixtures', or AVATAR_WORN's (tools/release_check: motions of the designer's).
fn pages() -> std::path::PathBuf { std::env::var_os("AVATAR_WORN").map_or_else(|| out_dir().join("worn"), Into::into) }

/// The same clothes put on the kit, bent by the engine itself.
fn rigged(kit: &Arc<V2Kit>, items: &[&str]) -> Arc<WornBody> {
    let files: Vec<Vec<u8>> = items.iter().map(|id| std::fs::read(pages().join(format!("v2/items/{id}.json"))).unwrap()).collect();
    Arc::new(WornBody::wearing(kit, &files.iter().map(|f| &f[..]).collect::<Vec<_>>()).unwrap())
}
fn kit() -> Arc<V2Kit> {
    Arc::new(V2Kit::from_json(&std::fs::read(pages().join("v2/kit.json")).expect("no fixtures: run engine/scripts/fixtures.sh")).unwrap())
}

/// The fixture bundle with the things carried, which are not among its own.
fn bundle_carried() -> Bundle {
    let (mut files, more) = (files_of(out_dir().join("bundle")), files_of(out_dir().join("worn/carried")));
    let [mut manifest, theirs] = [&files, &more].map(|f| serde_json::from_slice::<serde_json::Value>(&f["manifest.json"]).unwrap());
    for (k, v) in theirs["items"].as_object().unwrap() { manifest["items"][k] = v.clone() }
    files.extend(more.into_iter().filter(|(name, _)| name.starts_with("items/")));
    files.insert("manifest.json".into(), manifest.to_string().into_bytes());
    Bundle::from_files(&files).unwrap()
}

/// 스쿼트 has the arms' copies in front from its first frame: a see-through ring was drawn on both arms, twice as deep.
#[test]
fn what_a_hand_holds_is_drawn_once_under_an_arms_copy_in_front() {
    let mut worn = selection(&common::combo("wind"));
    worn.insert("bddeco".into(), "item005".into());
    let mut engine = AvatarEngine::new(&bundle_carried(), &worn).unwrap();
    assert!(engine.missing().is_empty(), "{:?}", engine.missing());
    engine.wear(Some(rigged(&kit(), &["top/top002", "bottom/bottom001"])));
    let after = engine.motion_duration("squat").unwrap() + 0.01;
    let mut at = |start: f64| { engine.play_motion("squat", start, 0.0).unwrap(); engine.seek(after); engine.render(545, 763).to_vec() };
    let (rest, first) = (at(0.0), at(after));
    let far = rest.chunks(4).zip(first.chunks(4)).filter(|(a, b)| a.iter().zip(*b).any(|(x, y)| x.abs_diff(*y) > 24)).count();
    assert!(far < 545 * 763 / 250, "{far} pixels"); // (0.18%: the sleeves' edges; twice drawn 1.07%)
}

#[test]
fn a_worn_bodys_motions_are_the_pages() {
    let bundle = bundle_carried();
    let picks: Vec<serde_json::Value> = serde_json::from_slice(&std::fs::read(pages().join("picks.json")).unwrap()).unwrap();
    let native = if std::env::var_os("AVATAR_WORN").is_some() { pages().join("engine") } else { out_dir().join("native") };
    std::fs::create_dir_all(&native).unwrap();
    let kit = kit();
    let (mut worst, mut far) = ((0.0, String::new()), vec![]);
    for (p, live) in picks.iter().flat_map(|p| [(p, false), (p, true)]).filter(|(p, live)| *live || p["baked"] == true) {
        let [case, combo, motion] = ["case", "combo", "motion"].map(|k| p[k].as_str().unwrap());
        let (combo, frame) = (common::combo(combo), p["frame"].as_u64().unwrap());
        let mut worn = selection(&combo);
        worn.extend(p["carried"].as_object().unwrap().iter().map(|(k, v)| (k.clone(), v.as_str().unwrap().to_string())));
        let mut engine = AvatarEngine::new(&bundle, &worn).unwrap();
        assert!(engine.missing().is_empty(), "{:?}", engine.missing());
        let items: Vec<&str> = p["items"].as_array().unwrap().iter().map(|i| i.as_str().unwrap()).collect();
        engine.wear(Some(if live { rigged(&kit, &items) } else { body(case) }));
        engine.play_motion(motion, 0.0, 0.0).unwrap();
        engine.seek(frame as f64 / 30.0);
        let name = format!("{case}__{motion}__{frame}");
        let rgba = engine.render(545, 763).to_vec();
        tiny_skia::Pixmap::from_vec(rgba.clone(), tiny_skia::IntSize::from_wh(545, 763).unwrap()).unwrap()
            .save_png(native.join(format!("worn__{name}{}.png", if live { "__live" } else { "" }))).unwrap();
        let reference = tiny_skia::Pixmap::load_png(pages().join(format!("{name}.png"))).unwrap();
        let o = off(&rgba, &reference, background(&combo));
        println!("{name}{}: {o:.5}", if live { " bent here" } else { "" });
        if o >= if motion == "auto_celebrate" || case == "barbell" && frame == 3 { MAX_OFF_CONFETTI } else { MAX_OFF } { far.push(format!("{name} {live} {o:.5}")) }
        if o > worst.0 {
            worst = (o, name);
        }
    }
    println!("worst {:.5} at {}", worst.0, worst.1);
    assert!(far.is_empty(), "{far:?}");
}

/// A bundle without v1's clothes (engine_bundle.py --no-outfits) draws the same avatar in v2's.
#[test]
fn the_clothes_of_v1_are_not_needed() {
    let mut files = files_of(out_dir().join("bundle"));
    let whole = Bundle::from_files(&files).unwrap();
    let mut manifest: serde_json::Value = serde_json::from_slice(&files["manifest.json"]).unwrap();
    let outfits = ["top/", "bottom/", "setup/", "shoes/", "socks/", "spitem/"];
    let all = manifest["items"].as_object().unwrap().len();
    manifest["items"].as_object_mut().unwrap().retain(|k, _| !outfits.iter().any(|s| k.starts_with(s)) || k.ends_with("_inner"));
    assert!(manifest["items"].as_object().unwrap().len() < all);
    files.insert("manifest.json".into(), manifest.to_string().into_bytes());
    let bare = Bundle::from_files(&files).unwrap();
    let kit = kit();
    let picks: Vec<serde_json::Value> = serde_json::from_slice(&std::fs::read(out_dir().join("worn/picks.json")).unwrap()).unwrap();
    for p in &picks {
        let mut worn = selection(&common::combo(p["combo"].as_str().unwrap()));
        worn.retain(|k, _| !outfits.contains(&format!("{k}/").as_str()));
        let items: Vec<&str> = p["items"].as_array().unwrap().iter().map(|i| i.as_str().unwrap()).collect();
        let draw = |bundle: &Bundle| {
            let mut engine = AvatarEngine::new(bundle, &worn).unwrap();
            engine.wear(Some(rigged(&kit, &items)));
            engine.play_motion(p["motion"].as_str().unwrap(), 0.0, 0.0).unwrap();
            engine.seek(p["frame"].as_u64().unwrap() as f64 / 30.0);
            engine.render(545, 763).to_vec()
        };
        assert!(draw(&whole) == draw(&bare), "{p}");
    }
}

fn plan(name: &str) -> Arc<Performance> {
    Arc::new(Performance::from_json(&std::fs::read(out_dir().join(format!("performances/{name}.json"))).unwrap()).unwrap())
}

/// Share of the pixels that change by more than 40 in a channel between two frames.
fn change(a: &[u8], b: &[u8]) -> f64 {
    a.chunks(4).zip(b.chunks(4)).filter(|(p, q)| (0..3).any(|j| p[j].abs_diff(q[j]) > 40)).count() as f64 / (a.len() / 4) as f64
}

#[test]
fn an_acting_goes_on_a_worn_body_and_what_cuts_a_gesture_does_not_jump() {
    goes_on(body("plain"), &["auto_think", "st_wave"]);
}
#[test]
fn an_acting_goes_on_clothes_the_engine_bends() {
    let kit = kit();
    let body = rigged(&kit, &["top/top001", "bottom/bottom001"]);
    let names = body.motion_names();
    goes_on(body, &names.iter().map(String::as_str).collect::<Vec<_>>());
}
fn goes_on(body: Arc<WornBody>, names: &[&str]) {
    let bundle = Bundle::from_files(&files_of(out_dir().join("bundle"))).unwrap();
    let mut engine = AvatarEngine::new(&bundle, &selection(&common::combo("wind"))).unwrap();
    let own = engine.motion_names();
    engine.wear(Some(body));
    assert_eq!(engine.motion_names(), names);
    let bundles = own.iter().find(|n| !names.contains(&n.as_str())).unwrap();
    assert!(engine.play_motion(bundles, 0.0, 0.0).is_err() && !engine.playing());
    // a wave at 3.7 s; another plan is taken up in the middle of it, a fixed motion in the middle of that plan's own
    let (first, second) = (plan("effects__other"), plan("greeting__me"));
    let (cut, cut_again) = (4.6, 11.2);
    engine.play(first).unwrap();
    let mut frames: Vec<Vec<u8>> = Vec::new();
    let (mut swapped, mut fixed) = (false, false);
    for k in 90..460 {
        let t = k as f64 / 30.0;
        engine.seek(t);
        if t >= cut && !swapped {
            engine.play_blended(second.clone(), 0.2).unwrap();
            swapped = true;
        }
        if t >= cut_again && !fixed {
            engine.play_motion("auto_think", t, 0.2).unwrap();
            fixed = true;
        }
        frames.push(engine.render(273, 382).to_vec());
    }
    // (over by 14.9 s: up to 20 frames of letting go of the wave, then its 3 s)
    assert!(!engine.playing());
    assert_eq!(engine.motion_duration("auto_think"), Some(3.0));
    // the hand is up beside the face at 4.1 s and was not at 3.6 s
    let raised = |t: f64| { let f = &frames[(t * 30.0) as usize - 90]; (190..215).flat_map(|y| (160..200).map(move |x| (y * 273 + x) * 4)).map(|i| f[i..i + 3].to_vec()).collect::<Vec<_>>() };
    let moved = raised(3.6).iter().zip(raised(4.1)).filter(|(p, q)| (0..3).any(|j| p[j].abs_diff(q[j]) > 40)).count();
    assert!(moved > 100, "the body does not wave: {moved} px");
    // a jump is one frame that changes far more than those beside it
    let changes: Vec<f64> = frames.windows(2).map(|w| change(&w[0], &w[1])).collect();
    for (k, w) in changes.windows(3).enumerate() {
        assert!(w[1] < 0.005 + 2.0 * w[0].max(w[2]), "a jump at {:.2} s: {w:?}", (k + 92) as f64 / 30.0);
    }
    // taken off: the avatar as it was
    engine.wear(None);
    assert_eq!(engine.motion_names(), own);
    let bare = AvatarEngine::new(&bundle, &selection(&common::combo("wind"))).unwrap().render(273, 382).to_vec();
    assert!(engine.render(273, 382) == &bare[..]);
}

/// The bowl of noodles goes round by itself on the app's clock (100 frames at 30 a second), at rest and whatever motion plays.
#[test]
fn a_bowl_of_noodles_goes_round_by_itself() {
    let bundle = Bundle::from_files(&files_of(out_dir().join("bundle"))).unwrap();
    let mut engine = AvatarEngine::new(&bundle, &selection(&common::combo("wind"))).unwrap();
    engine.wear(Some(rigged(&kit(), &["spitem004"])));
    let draw = |e: &mut AvatarEngine, name: &str| {
        let rgba = e.render(545, 763).to_vec();
        tiny_skia::Pixmap::from_vec(rgba.clone(), tiny_skia::IntSize::from_wh(545, 763).unwrap()).unwrap()
            .save_png(out_dir().join(format!("native/worn__noodles__{name}.png"))).unwrap();
        rgba
    };
    std::fs::create_dir_all(out_dir().join("native")).unwrap();
    // no motion: the time of `tick`
    let still = draw(&mut engine, "0");
    for _ in 0..50 { engine.tick(1.0 / 30.0) }
    let half = draw(&mut engine, "50");
    assert!(change(&still, &half) > 0.005, "{}", change(&still, &half));
    for _ in 0..50 { engine.tick(1.0 / 30.0) }
    assert!(change(&still, &draw(&mut engine, "100")) < 1e-4);
    // a motion past its end is at rest: the clock given goes on, and a round later all is as it was
    engine.play_motion("squat", 0.0, 0.0).unwrap();
    let mut at = |t: f64| { engine.seek(t); draw(&mut engine, "played") };
    let (a, b, c) = (at(20.0), at(20.0 + 50.0 / 30.0), at(20.0 + 100.0 / 30.0));
    assert!(change(&a, &b) > 0.005 && change(&a, &c) < 1e-4, "{} {}", change(&a, &b), change(&a, &c));
}

/// Let go of midway, a waddle's dust goes where it is while the body goes back to rest: no frame jumps.
#[test]
fn a_motion_with_effects_of_its_own_is_let_go_of_without_a_jump() {
    let bundle = Bundle::from_files(&files_of(out_dir().join("bundle"))).unwrap();
    let mut engine = AvatarEngine::new(&bundle, &selection(&common::combo("wind"))).unwrap();
    engine.wear(Some(rigged(&kit(), &["top/top001", "bottom/bottom001"])));
    engine.play_motion("m2_00000003", 0.0, 0.0).unwrap();
    let mut frames = vec![];
    for k in 15..70 {
        let t = f64::from(k) / 30.0;
        engine.seek(t);
        if k == 40 { engine.play_motion("st_wave", t, 0.2).unwrap() }
        frames.push(engine.render(273, 382).to_vec());
    }
    let changes: Vec<f64> = frames.windows(2).map(|w| change(&w[0], &w[1])).collect();
    for (k, w) in changes.windows(3).enumerate() { assert!(w[1] < 0.01 + 2.0 * w[0].max(w[2]), "a jump at frame {}: {w:?}", k + 17) }
}

/// A walk goes round as often as asked: its drawn frames over again, no frame jumping where a round ends.
#[test]
fn a_walk_goes_round_as_often_as_asked() {
    let bundle = Bundle::from_files(&files_of(out_dir().join("bundle"))).unwrap();
    let (hairy, mut bald) = (selection(&common::combo("wind")), selection(&common::combo("wind")));
    bald.remove("hair");  // (hair bends by the length of the whole motion)
    let fresh = |items: &[&str], hair: bool| { let mut e = AvatarEngine::new(&bundle, if hair { &hairy } else { &bald }).unwrap(); e.wear(Some(rigged(&kit(), items))); e };
    for items in [&["top/top001", "bottom/bottom001"][..], &["top/top001", "bottom/bottom014"], &["setup034"], &["spitem003"]] {
        let shown = |rounds: Option<u32>, last: u32, hair: bool| -> Vec<Vec<u8>> {
            let mut e = fresh(items, hair);
            match rounds { None => e.play_motion("walk_left", 0.0, 0.0), Some(n) => e.play_motion_rounds("walk_left", 0.0, 0.0, n) }.unwrap();
            (0..=last).map(|f| { e.seek(f64::from(f) / 30.0); e.render(273, 382).to_vec() }).collect()
        };
        let drawn = shown(None, 104, false);
        for (a, b) in drawn.iter().zip(shown(Some(4), 104, false)) { assert_eq!(change(a, &b), 0.0) }
        for rounds in [0, 1, 6] {
            let last = 40 + 16 * rounds;
            let got = shown(Some(rounds), last, false);
            for (f, p) in got.iter().enumerate() {
                let f = f as u32;
                let from = if f < 20 { f } else if f >= last - 20 { f + 104 - last } else { 20 + (f - 20) % 64 };
                assert!(change(p, &drawn[from as usize]) < 2e-3, "{items:?} {rounds} rounds, frame {f}: {}", change(p, &drawn[from as usize]));
            }
            let steps: Vec<f64> = shown(Some(rounds), last, true).windows(2).map(|w| change(&w[0], &w[1])).collect();
            for (k, w) in steps.windows(3).enumerate() { assert!(w[1] < 0.01 + 2.0 * w[0].max(w[2]), "{items:?} {rounds} rounds, a jump at frame {}: {w:?}", k + 2) }
        }
        let mut e = fresh(items, true);
        e.play_motion_rounds("walk_right", 1.0, 0.0, 6).unwrap();
        e.seek(1.0 + 135.0 / 30.0);
        assert!(e.playing());
        e.seek(1.0 + 137.0 / 30.0);
        assert!(!e.playing());
        assert!(e.play_motion_rounds("squat", 0.0, 0.0, 6).is_err() && e.play_motion_rounds("walk_left", 0.0, 0.0, avatar_engine::MAX_ROUNDS + 1).is_err());
        e.wear(None);
        assert!(e.play_motion_rounds("walk_left", 0.0, 0.0, 6).is_err());
    }
}

/// A kit whose effects or face are broken is refused or drawn, never a panic.
#[test]
fn broken_effects_never_panic() {
    let whole: serde_json::Value = serde_json::from_slice(&std::fs::read(out_dir().join("worn/v2/kit.json")).unwrap()).unwrap();
    let bundle = Bundle::from_files(&files_of(out_dir().join("bundle"))).unwrap();
    let mut engine = AvatarEngine::new(&bundle, &selection(&common::combo("wind"))).unwrap();
    let (mut refused, mut drawn) = (0, 0);
    let e = "/motions/m2_00000003/effects";
    let null = serde_json::Value::Null;
    for (at, to) in [(format!("{e}/0/shapes/0/d"), "M0 0L1".into()), (format!("{e}/0/shapes/0/d"), "".into()), (format!("{e}/0/shapes/0/width"), 1e300.into()), (format!("{e}/0/on"), "tail".into()),
                     (format!("{e}/0/tracks/from"), serde_json::json!([[5, 0], [5, 1]])), (format!("{e}/0/tracks/to"), serde_json::json!([[0, -9], [60, 9]])), (format!("{e}/2/scatter/count"), 1_000_000_000.into()),
                     (format!("{e}/2/scatter/count"), 0.into()), (format!("{e}/2/scatter/fall"), 1e300.into()), (format!("{e}/2/scatter/over"), 99999.0.into()), (format!("{e}/2/scatter"), null.clone()), (e.into(), null),
                     ("/motions/m2_00000003/look/gaze_x".into(), serde_json::json!([])), ("/motions/m2_00000003/look/feel_sulky".into(), serde_json::json!([[0, 9e4], [60, -9e4]]))] {
        let mut kit = whole.clone();
        *kit.pointer_mut(&at).unwrap_or_else(|| panic!("no {at}")) = to;
        let Ok(kit) = V2Kit::from_json(kit.to_string().as_bytes()) else { refused += 1; continue };
        engine.wear(Some(rigged(&Arc::new(kit), &["top/top001", "bottom/bottom001"])));
        if engine.play_motion("m2_00000003", 0.0, 0.0).is_ok() { for t in [0.0, 0.7, 1.4, 2.0] { engine.seek(t); engine.render(273, 382); } }
        drawn += 1;
    }
    assert!(refused >= 8 && drawn >= 3, "{refused} refused, {drawn} drawn");
}
