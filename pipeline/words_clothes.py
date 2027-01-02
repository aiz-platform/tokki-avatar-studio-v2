"""The clothes' own shapes for 말로 만들기 (words_make.py): a trunk, two sleeves, trousers, a skirt, a shoe and a sock, each told by a
few numbers and always cut to the body, so that what Claude draws on them bends at the elbows and the knees as the
catalog's clothes do. Path data in and out; no other module's code.

Measured from the catalog's top001, top016, top029, bottom002, bottom005 and shoes001.
"""
MIDDLE = 99.95                                     # the body's own middle
SEAM = "M99.7 188L100.2 188L100.2 {y}L99.7 {y}Z"  # the line between two legs, as the catalog's trousers have it
# {kind: the least and the most of each of its numbers}
SIZES = {"torso": [(8.6, 12.5), (4, 14), (156, 188), (5, 13), (143, 160)],  # (longer than the crotch, the trousers under it are drawn in to its hem and step out below it)
         "sleeve": [(.2, 1), (0, 5), (0, 6), (-.5, 6)],
         "trousers": [(171, 182), (186, 228), (9, 11.5), (9.8, 14), (10.5, 15.5), (11, 16)],
         "skirt": [(171, 182), (186, 228), (9, 11.5), (10, 17), (10.5, 19), (11, 21)],
         "shoe": [(205, 227), (5.5, 8), (0, 2)],
         "sock": [(176, 224)]}
SIZES |= {"sleeve_side": [*SIZES["sleeve"], (1.2, 5), (.4, .8)], "leg_side": [*SIZES["trousers"][:2], *SIZES["skirt"][2:], (0, 8), (.5, 6)]}
OUTER, WRIST, ARMPIT, INNER = (117.435, 151.12), (124.02, 194.11), (109, 160.77), (114.34, 195.59)  # the picture's right sleeve
ARMPIT_AT = .19                                    # how far down the sleeve the armpit is


def _p(x, y):
    return f"{x:.2f} {y:.2f}"


def _through(pts):
    """Curves through the points, from the first (not moved to)."""
    out = []
    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        out.append(f"C{_p(b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6)} {_p(c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6)} {_p(*c)}")
    return "".join(out)


def _both(right):
    """The points of a right side, top to bottom, closed with their mirror image."""
    left = [(2 * MIDDLE - x, y) for x, y in reversed(right)]
    return f"M{_p(*right[0])}{_through(right)}L{_p(*left[0])}{_through(left)}Z"


def torso(chest, hem, y, shoulder, neck):
    """A trunk with no sleeve: half as wide as said under the arms, at its hem y and at the shoulders; neck: where the neckline's middle is."""
    m, s = MIDDLE, min(shoulder, 12.2)
    w = min(4.67, s - 1)
    top = 143.5 + .7 * (s > 11)  # (inside the round of a sleeve's shoulder)
    side = [f"L{_p(m + s, top)}C{_p(m + s + .8 * (s > 11), 146.5)} {_p(m + chest + .1, 154)} {_p(m + chest, 160.2)}L{_p(m + hem, y)}",
            f"L{_p(m - hem, y)}L{_p(m - chest, 160.2)}C{_p(m - chest - .1, 154)} {_p(m - s - .8 * (s > 11), 146.5)} {_p(m - s, top)}L{_p(m - w, 142.9)}"]
    return (f"M{_p(m + w, 142.9)}{side[0]}{side[1]}C{_p(m - w, max(143, neck - 1.8))} {_p(m - w * .55, neck)} {_p(m, neck)}"
            f"C{_p(m + w * .55, neck)} {_p(m + w, max(143, neck - 1.8))} {_p(m + w, 142.9)}Z")


def _outer(end, upper, elbow, cuff):
    """(how far the cloth stands off at t of the arm, the sleeve's outer line from the shoulder down)."""
    stations = [(0, 0), (.25, upper), (.55, elbow), (1, cuff)]

    def off(t):
        t = min(1, t / max(end, .55))  # (a short sleeve's own cuff is at its end)
        for (a, x), (b, y) in zip(stations, stations[1:]):
            if t <= b:
                return x + (y - x) * (t - a) / (b - a)
        return cuff
    return off, [(OUTER[0] + (WRIST[0] - OUTER[0]) * t + .9885 * off(t), OUTER[1] + (WRIST[1] - OUTER[1]) * t - .1515 * off(t)) for t in (end * i / 4 for i in range(5))]


def _band(line, gap, width):
    """A band of that width along a line going down the picture's right, `gap` in from it."""
    def at(g):
        out = []
        for i, (x, y) in enumerate(line):
            (ax, ay), (bx, by) = line[max(i - 1, 0)], line[min(i + 1, len(line) - 1)]
            long = ((bx - ax) ** 2 + (by - ay) ** 2) ** .5
            out.append((x - (by - ay) / long * g, y + (bx - ax) / long * g))
        return out
    near, far = at(gap if gap else -.4), at(gap + width)
    return f"M{_p(*near[0])}{_through(near)}L{_p(*far[-1])}{_through(far[::-1])}Z"


def sleeve_side(end, upper, elbow, cuff, gap, width):
    """From the round of the shoulder down the sleeve (begun on the trunk, the converter leaves it all there)."""
    return _band([(114.5, 145.35), (116.65, 148.2), *_outer(end, upper, elbow, cuff)[1]], gap, width)


def sleeve(end, upper, elbow, cuff):
    """The picture's right sleeve with its shoulder, to `end` of the arm (1: the wrist), standing off the arm by so much at each place."""
    off, outer = _outer(end, upper, elbow, cuff)

    def inside(t):
        k, o = (t - ARMPIT_AT) / (1 - ARMPIT_AT), off(t) * .25 * min(1, max(0, t - .8) / .2)  # (the trunk is beside it: it hardly stands off inward)
        return ARMPIT[0] + (INNER[0] - ARMPIT[0]) * k - .9885 * o, ARMPIT[1] + (INNER[1] - ARMPIT[1]) * k + .1515 * o
    last = max(end, ARMPIT_AT + .02)
    inner = [inside(ARMPIT_AT + (last - ARMPIT_AT) * i / 3) for i in (3, 2, 1, 0)]
    return (f"M104.62 142.9L106.58 142.89C111.8 142.25 116.63 145.88 {_p(*outer[0])}{_through(outer)}L{_p(*inner[0])}{_through(inner)}L104.62 161Z")


def trunk(at):
    """Where the trunk ends and the sleeves begin, in a top with that torso: the torso inside the armholes."""
    m, w = MIDDLE, at[0]
    # (along the converter's own seam, a raglan's: what is painted past it turns with the arm, a thorn of the trunk's colour under it)
    hole = [(m + 3, 130), (m + 5.9, 145.6), (m + 7.5, 154), (m + w, 160.6), (m + 30, 160.6), (m + 30, 260)]
    return torso(*at), f"M{'L'.join(_p(x, y) for x, y in hole)}L{'L'.join(_p(2 * m - x, y) for x, y in reversed(hole))}Z"


def legs(y0, y1, waist, hip, knee, hem):
    """Trousers or a skirt from y0 to y1, half as wide as said at the top, at the crotch's height, at the knee and at the hem."""
    return _both(_leg(y0, y1, waist, hip, knee, hem))


def _leg(y0, y1, waist, hip, knee, hem):
    return [(MIDDLE + waist, y0), *((MIDDLE + w, y) for y, w in ((188, hip), (207, knee)) if y < y1 - 4), (MIDDLE + hem, y1)]


def leg_side(y0, y1, waist, hip, knee, hem, gap, width):
    return _band(_leg(y0, y1, waist, hip, knee, hem), gap, width)


def shoe(top, shaft, big):
    """The shoe at the picture's left, from the front; top under 226: a boot's shaft up to there."""
    a, b = 82.9 - big * .5, 95.5 + big * .3
    rim = f"M{_p(a, 226.2)}Q89.2 227.6 {_p(b, 226.2)}" if top > 225.5 else f"M{_p(a, 226.2)}L{_p(89.2 - shaft, top)}Q89.2 {top + 1:.2f} {_p(89.2 + shaft, top)}L{_p(b, 226.2)}"
    l, r = 78.8 - big, 97.9 + big * .6
    return (f"{rim}C{_p(b + .5, 228.6)} {_p(r - .8, 230.4)} {_p(r - .3, 232.6)}C{_p(r, 233.9)} {_p(r + .1, 235)} {_p(r, 236.3)}C{_p(r - .1, 237.2)} {_p(r - .6, 237.65)} {_p(r - 1.5, 237.7)}"
            f"L{_p(l + 1.5, 237.7)}C{_p(l + .6, 237.65)} {_p(l + .1, 237.2)} {_p(l, 236.3)}C{_p(l - .1, 235)} {_p(l, 233.9)} {_p(l + .3, 232.6)}C{_p(l + 1, 230.2)} {_p(a - .9, 229.2)} {_p(a, 226.2)}Z")


def sock(top):
    """The sock at the picture's left, from the front: the outline all of socks_v2/ have."""
    y = 226.5 - top
    return (f"M{_p(82.5 + y * .104, top)}L82.5 226.5C82.1 229.2 79.7 230.6 79.7 234C79.7 236.6 81.1 237.8 83.5 237.8L93.6 237.8"
            f"C96 237.8 97.2 236.6 97.2 234C97.2 230.8 96.1 229.2 95.8 226.5L{_p(95.8 + y * .072, top)}Z")


SHAPE = {"torso": torso, "sleeve": sleeve, "trousers": legs, "skirt": legs, "shoe": shoe, "sock": sock, "sleeve_side": sleeve_side, "leg_side": leg_side}
BOTH = ("sleeve", "sleeve_side", "leg_side")  # drawn on the two sides

# ---------------------------------------------------------------- said to Claude (words_make.py puts its own parts round these)
CANVAS = """THE CANVAS: 200 x 280, y down. The avatar stands facing us, its middle x 99.95, both sides alike. You draw only the {what}.
- The head is big and drawn over everything above y 144. The neck's skin: x 95.3 to 104.6, y 139 to 147.
- The trunk: x 90.8 to 109 at the armpits (y 161), 89 to 111 at y 184. The arms hang aslant beside it: from the shoulder (117, 151) to the wrist, x 114 to 124 at y 195, \
the elbow at about y 172; the other one mirrored. Between arm and trunk a thin gap opens under the armpit. The hands, 5 round, at (80, 200) and (120, 200).
- The waist y 178 to 183; the legs part at y 188; the knees y 207; the ankles y 222 to 226; the shoes x 77 to 99 and 101 to 123, y 226 to 238.

IT MOVES. A program cuts the clothes at the shoulders, elbows, waist, hips and knees and turns the parts: the arms go over the head, across the chest and behind the back, the legs sit, squat and kick. So:
- The body shapes below are made to the body: always build the mass of them, with your numbers; they bend well. Other steps only add to or cut from them a little.
- What is drawn on the cloth lies wholly on one part (the chest, one upper arm, a thigh), or is a plain band straight across a limb or the trunk. \
Nothing runs from the trunk onto a sleeve except a band across both; no small motif at an elbow (sleeve y 167 to 177), a knee (y 202 to 212), an armpit, or over the middle line of trousers.
- Nothing hangs free off the cloth's edge (no fringe, ribbon, chain or flap outside the outline): it would be torn off. What stands out (a frill) is in the mass too, at most 2 out. \
A cargo pocket does not stand out: it is painted on the leg, at y 190 to 201, a flap (tone 0.16) over a body a little darker (tone 0.07), both run past the leg's outer edge and cut there by clip. Put in the mass it steps the side and comes loose as the leg folds.
"""
SHAPES_SAID = {"torso": """- torso at [chest, hem, y, shoulder, neck]: the trunk. Half widths: chest under the arms (9.1 with sleeves, always, or the arms cannot part from it; with none to 11), hem (10.7 straight, 11.6 loose, with long sleeves no more than 12; 8.5 drawn in). y: the hem's height (165 to 172 cropped, 184 usual, \
188 the longest: what hangs lower, a long coat or a robe, is a skirt of the same colour in a whole outfit). shoulder: half width at the shoulders: 12.2 with sleeves or for a wide vest, 8 to 10 a tank top. neck: the y of the neckline's lowest place: 143 closed, 146.9 round, 150 to 156 low. For a V or a square neck use 143 and cut a path.
""", "sleeve": """- sleeve at [end, upper, elbow, cuff]: BOTH sleeves with their round shoulders, drawn once. end: how far down the arm, 1 the wrist, 0.5 the elbow, 0.28 a T-shirt's, 0.45 an oversized one's. The others: how far the cloth stands off the arm at the upper arm, the elbow and the cuff: \
0 close, 1 to 2 loose, 3 to 5 a puff or a bell; a cuff of 0 drawn in under a wide elbow makes a balloon sleeve. The upper arm is at most 1.6 less than the elbow.
""", "trousers": """- trousers at [y0, y1, waist, hip, knee, hem]: both legs, the line between them drawn by itself. y0 177.5; y1 the hem: 226.4 long, 215 to 222 cropped, 200 to 206 shorts. Half widths of the two together: waist 9.9, hip (y 188) 10.5 straight, 12 to 13.5 loose, \
knee 11.6 straight, 13 to 15 wide, hem 12.7 straight, 14.5 to 16 wide or flared. The bare legs are 12 (y 205) to 12.6 (y 222) wide: a hem is never under 12.7; joggers and balloon trousers are 12.7 there under a wider knee.
""", "skirt": """- skirt at [y0, y1, waist, hip, knee, hem]: one cloth, no legs. y0 177.5; y1 200 to 204 mini, 208 to 214 knee, 220 to 226 long. Half widths: waist 9.9, hip 11 to 14, knee 12 to 17, hem 13.5 straight, 15 to 19 flared.
""", "shoe": """- shoe at [top, shaft, big]: the ONE shoe at the left of the picture, x 78 to 98; the program mirrors everything you draw here to the other foot, so draw only this one and stay under x 99.5. \
top 226.2 a low shoe, 222 an ankle boot, 210 to 218 a boot; shaft: half the boot's width, 6.3; big 0 to 2: a chunky sole.
Boots worn over trousers: the trousers hide a tall shoe. Make the shoe low (226.2) and paint the shaft on the trousers as a detail in the boot's colour, from y 210 down past the hem, its upper edge a clear shape (a point, a band). A tall shoe is for bare legs and under a skirt.
""", "sock": """- sock at [top]: the ONE sock at the left of the picture, foot and leg, x 79.7 to 97.2, its edges a little outside the leg's. top: 222 an ankle sock, 216 a crew sock, 212 the longest that may have any pattern, 202 to 206 a knee sock, 178 one over the knee (only when asked). The knee crumples what is on it: a knee sock is plain from its top down to y 209, its first stripe under that.
"""}
FEET_CANVAS = """THE CANVAS: 200 x 280, y down. The avatar stands facing us. You draw only the {what}, seen straight from the FRONT, toes towards us: no side view, no toe pointing sideways.
- You draw the ONE at the left of the picture; the program mirrors it to the other foot. Never use mirror, and stay left of x 99.4.
- The leg comes down to the ankle, x 82.9 to 95.5 at y 226; the foot's middle is x 88.4 to 89; the sole stands on y 237.8. The front of the foot, y 230 to 237, is its toe; the instep, y 226 to 231, is where laces, a bow or a buckle go.
- It is small, 20 wide and 12 high, and seen smaller still: one idea of shape and colour, large. A motif is 5 to 9 across, in the middle of the toe or the leg.

IT MOVES. The feet step, kick and hang, each {what} whole on its foot; trousers come down over what is above y 226, and short ones leave it bare. So what tells the thing is on the foot itself, under y 226, unless it is a boot or a sock.
"""
FEET_SITS = {"shoes": """- The sole is a band of the shoe's own outline, 2 to 3.5 high at the bottom, its upper edge bowed down in the middle; not a plate wider than the shoe. A toe cap is a half round 13 wide standing on the sole. Fine lines (a seam, laces) are 0.5 to 1 thick, two to four of them.
- What stands out of the outline (ears, a bow, fur, a chunky sole) is in the mass too, at most 3 out to the left, 1.2 to the right, and not above y 220 but for a boot.
- An open shoe (a sandal, a slipper, a mary jane) shows the bare foot: lay the skin on the mass first, color #F39F8D, clip true, where it is open, then the straps over it in the shoe's colour. A mary jane: the opening is a round tongue of skin, x 83 to 95.5, from the top down to y 232.4, with one strap of the shoe's colour 2 high across its middle (y 228 to 230), skin seen above and below it, and its buckle, 5 or more across, on the strap.
- A head on the foot (a duck, a rabbit: a slipper) is one big round dome on the shoe, from y 221 down into the shoe's sides with no dent, at least as wide as the ankle (x 82 to 96) from y 224.5 on, or the leg's corners show beside it under a long hem. Its face is large: eyes 3 across, the beak or nose 10 or more.
- Chunky sneakers: big 1.5 to 2, a sole 3.5 to 4 high in two tones, panels of two or three colours, fat laces. Boots: a shaft up to y 210 to 218, 6.6 wide, its rim a band.
""", "socks": """- A rib is a band 2.5 to 3 high at the top in another colour or tone; the toe's cap, from y 232.5 down with its edge bowed up, another.
- A sock whose top is over y 212 is plain, or has bands straight across from edge to edge, each 2 or more high, and nothing else above y 226: no motif, no rib lines, no shade, no roll or frill standing out there (the program draws that part anew from its colours alone). Its foot may have a cap or a motif.
- What stands out (a frill, a scrunched roll at the top, a small ear) is in the mass too, at most 1.5 out.
- A pattern is 4 to 7 big motifs, or one large one on the leg and the same one on the toe; one cut by the edge is fine.
"""}
LAID = """In details, `on` says which part of a top a detail is kept to: "trunk", "sleeves", or "all" (a stripe across both; always "all" for a bottom and shoes). clip true keeps it inside the cloth, so draw it a little too big: \
sleeves of another colour (a varsity jacket, a raglan) are the sleeve step again with on "sleeves"; a hem band is a rectangle over the hem with on "trunk"; cuffs are a shape over the wrists, y 190 to 198, with on "sleeves". \
A stripe down the outer side of a limb: sleeve_side at [the sleeve's four numbers, gap, width] or leg_side at [the trousers' or skirt's six, gap, width], both sides at once. On a sleeve it runs from the shoulder down, gap 1.2 to 3 (never at the edge), width 0.5 to 0.8 (wider does not bend); on a leg gap 0 at the very edge or more, width 1 to 2.5. A second with a bigger gap makes two stripes. A line down the trunk's sides is a path of one width, 1.8 to 3 at the very edge from y 158 down to the belt, never a wedge: it meets the trousers' stripe there. Nothing small (a star, a badge) on the shoulder: the arm turning cuts it; a band round the upper arm, y 158 to 166, turns with it. \
An open jacket: the jacket is the mass, and the shirt under it is a strip laid down its middle (a path), its edges the jacket's. \
Draw a seam, a pocket's edge or a fold as a thin bar or path, 0.5 thick, color "", tone 0.15: two to six such lines make it a made thing.
"""
SITS = """- Read small: one strong idea of colour or shape (colour blocks, one big motif on the chest, a bold stripe), the rest plain. The silhouette comes first: cropped, oversized, wide, puffed, drawn in; a piece of today, as sold to people in their twenties, unless another time or a costume is asked.
- A motif on the chest is 8 to 14 across, its middle (99.95, 165); a small badge 3 to 5, at (105, 157).
"""
TOP_MORE = """- Keep the neck simple: a thin ring around the neck hole (about 1 wide) and, if the theme needs it, one small motif on the chest. No big jagged or many-pointed collar: it is small under the chin and reads as a ragged bib.
- The shoulders are of the cloth's own colour (`color`), always: the program paints them again with it when the arm turns. So a sleeveless coat or a T-shirt worn over long sleeves of another colour has the COAT's colour as `color`, and the long sleeves are laid on it, on "sleeves": \
the same sleeve step as the mass's, then a cut, path M100 130L134 130L134 154L120 157L109.6 161.8L100 161.8Z with mirror, which leaves the coat's shoulder free.
- An opening in front (a suit, a coat, a robe, a hanbok) is laid on the trunk from the back to the front, every piece on "trunk": what is worn under it, as a V from the neck (x 95.5 and 104.5, y 143) to its point; then the lapels or the collar, \
bands 2 to 3.5 wide along the V's two sides, in a colour or a tone that parts them from the cloth; then the tie, ribbon or buttons. A suit: the V's point at y 166 to 170, notched lapels, a white shirt, a tie 3 wide, one or two buttons under it, a small pocket square. \
Crossed over (a hanbok, a kimono): the V's point at y 158 to 162; the band from the picture's RIGHT of the neck lies on top and runs on past the middle to the picture's left, the other one ends under it; a thin white strip runs along the inner edge of both.
- A skirt is worn OVER the top's lower end: what lies on both (a sash, a bow, a ribbon's tail) is drawn on both, in the same place with the same numbers.
- A hanbok. Hers: a short jeogori (hem y 172, 10.5 wide, sleeves that swell at the elbow and close at the wrist with a cuff of another colour) over a full bell of a skirt (y0 171, y1 226, hem 18 to 21 wide, 4 to 6 long folds as thin bars that spread downwards), \
a ribbon tied at the collar's end, at the picture's left of the middle, with two long tails that end on the jeogori, and the tails' rest drawn on the skirt under it. His: a white or pale jeogori with full sleeves, its crossed collar seen in the V of a sleeveless coat of a deep colour (the coat's colour is `color` and covers the shoulders, or it reads as a waistcoat; the white sleeves, [1, 2.8, 3.6, 2.4], are laid on it as said above; the coat's own collar is two darker bands 4 wide, crossed, the upper one down to the sash, and the jeogori's collar shows only inside them, ending at their edge), a sash round the waist at y 178. \
The coat long, as worn outdoors: the bottom is a skirt of the coat's colour (y0 172.5, y1 212 to 214, hem 15 to 16), with its opening, folds and the sash's tails, and the white trousers under it are the shoes' tall shaft (top 208, shaft 7.4, white, the black shoe laid on below y 229). \
The coat short: y 186, over loose white trousers, full at the knee and drawn in at the ankle. Flowers or patterns: two or three small groups near a hem, not all over.
- A padded jacket is fat tubes, not stripes: few seams, 10 to 11 apart (on the trunk y 157, 167.5, 178), each a thin line 0.75 thick in a darker shade of the cloth, bowed down 1.5 in the middle, with a soft band 3.4 deep just above it, a little darker than the cloth; \
one tiny fold (1.7 high) rising from a seam on either side. Round each sleeve two seams alone, square to the arm, at y 166 and 182.5, clear of the elbow (y 172). Sleeves full, [1, 3.2, 4.8, 2.4]; a rib at the hem and the cuffs, 3 wide, in the darker shade; a fat stand collar over the neck's base (x 90 to 110, down to y 149) a little lighter, with the darker line under it; a zip 1.1 wide down the middle, light. \
Lengths: cropped y 180 (never a bare belly unless asked), plain y 187, a long coat as the hanbok's: a skirt of the same colour, its seams going on at the same distance.
- A hood lies behind and round the neck: add to the mass a path M86.4 143.2C86.4 140.7 88.4 138.7 90.9 138.7L109 138.7C111.5 138.7 113.5 140.7 113.5 143.2C113.5 145 112 147 109 148L91 148C88 147 86.4 145 86.4 143.2Z, \
cut the neck out of it (ellipse at [99.95, 142, 4.7, 4.9, 0]), and lay its folds and two cords as details. A high neck: a bar at [97, 141, 103, 141, 2.6]. A shirt's collar: two small pointed paths from the neck, y 142 to 149.
"""

