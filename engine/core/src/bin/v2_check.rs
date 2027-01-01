//! The checks of the clothes (v2/check.rs): v2_check <what engine_check.js wrote> <out .json> [threads] [motion ...] (-: no motion, the poses alone). Run by
//! tools/pose_rig_lab/engine_check.py.
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let [from, to, rest @ ..] = &a[..] else { return Err("usage: v2_check <asked.json> <found.json> [threads] [motion ...]".into()) };
    let threads = rest.first().map_or(Ok(8), |t| t.parse())?;
    let told = avatar_engine::v2_check(&std::fs::read(from)?, threads, rest.get(1..).unwrap_or(&[]))?;
    std::fs::write(to, serde_json::to_vec(&told)?)?;
    Ok(())
}
