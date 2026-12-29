import motions as motion_defs


def test_arms_stay_in_the_range_every_sleeve_takes():
    """Upper arms barely turn (a turned shoulder opens every sleeve's armpit: the hop's cheer once did),
    forearms fold at the elbow as far as the motions that look clean (docs/emotion-motion-guide.md 3.5). The one
    exception swings the screen-right arm in across the body (35 at most, the hand to the chin: think), drawn in
    front of it meanwhile (the arm's copies: motions.ARM_FRONT_TRACK), where no armpit opens."""
    for m in (make() for make in motion_defs.ALL):
        in_front = motion_defs.ARM_FRONT_TRACK in m.opacity
        limits = {"upperarm_L": (-8, 8), "upperarm_R": (-8, 35 if in_front else 8), "forearm_L": (-10, 52),
                  "forearm_R": (-150, 160)}
        for bone, (lo, hi) in limits.items():
            bm = m.bones.get(bone)
            if bm and bm.rotate:
                angles = [float(bm.rotate.value(f)) for f in range(m.frames + 1)]
                assert lo <= min(angles) and max(angles) <= hi, (m.name, bone, min(angles), max(angles))
