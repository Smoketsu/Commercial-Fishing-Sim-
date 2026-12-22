"""Paint for the refined fisherman. Run inside scene.py, which owns Nodes, srgb and bpy."""
HERO = dict(skin="e39a72", nose="dc6a50", beard="ece5d6", brow="e2d9c8", oil="ee9d10", oil2="d9820c", hat="f2a412", patch="c9731a", strap="5d4030", knit="efe6d0", stripe="24507e",
            glove="1f8f8c", boot="8c5230", bootband="e8d9b4", sole="d8c394", metal="d9a441", gold="e6ab35", band="7a3b24", thread="fff0c4", mouth="5a1418", tongue="d65a62", teeth="f8f0da")


HERO.update(period=.098, freckles=.65, hair_dark="b9a78f", hair_light="fffaf0", hair_shade="94765f", nose_red="b8392c", cheek="cf4f38", flesh_shade="a4503c", deep="5a2436")
# The other two, given as changes to the first. "<colour> <part>" dyes one part only.
CAST = {"hero": HERO,
        "bean": {**HERO, **dict(skin="eeb08c", nose="e2826a", beard="c4561c", brow="a9430f", oil="ec5f1c", oil2="cf4a12", patch="2c5a8c", strap="3a4250", stripe="2b5a96", glove="2f9a5a", boot="5b4636", bootband="d9c9a4", period=.120,
                 hair_dark="8a3208", hair_light="ec8a3c", hair_shade="7a3414", pom="f4ead6", **{"stripe beanie": "c8322a", "stripe beaniecuff": "c8322a", "period beanie": .110, "stripe scarf": "e9b62c", "stripe scarftail": "e9b62c", "period scarftail": .070})},
        "nug": {**HERO, **dict(skin="9a5a38", nose="8a4a30", brow="241814", oil="1f8a92", oil2="17707a", knit="f0bf2c", stripe="27345a", glove="e0452a", vest="f0531e", vestband="20242c", cap="23262e", goggle="f6c51e", hair_dark="120c0a", hair_light="5a4032", hair_shade="140c0a", flipper="22b0b8", rib="127a86",
                 metal="c9ccd0", cheek="a8432c", freckles=0.0, nose_red="7a3322", flesh_shade="5a281c", deep="3a1420", period=.090, lip="8a3a30")}}


def hero_surface(kind, part, who="hero"):
    HERO = CAST[who]; own = lambda k: HERO.get(k + " " + part, HERO.get(k))      # a part's own dye, or the character's
    mat = bpy.data.materials.new("hero " + part); N = Nodes(mat); b = N.b.inputs; set_ = lambda k, v: N.put(b[k], v)
    col = srgb(own(kind) or "ffffff"); z = N.n("ShaderNodeSeparateXYZ"); N.put(z.inputs[0], N.pos); z = z.outputs[2]
    if kind == "eye":                                        # warm white, big pupil, thin dark ring
        t = N.attr(); c = N.mix(srgb("fffaf0"), srgb("e6b9a4"), N.ramp(t, 48, 95, 0, .8)); c = N.mix(c, srgb("120d0b"), N.ramp(t, 25.5, 24.2))
        set_("Base Color", c); set_("Roughness", .10); return mat
    if kind in ("metal", "gold"):
        g = N.noise(60, 4); set_("Metallic", 1.0); set_("Base Color", N.mix(col, srgb("6d4a1c"), N.ramp(g, .52, .70, 0, .6))); set_("Roughness", N.ramp(g, .35, .65, .22, .42)); return mat
    if kind == "fish":                                       # t: 0 on the belly, 1 along the back
        t = N.attr(); wob = N.m("ADD", N.attr("u"), N.m("MULTIPLY", N.noise(14, 2), .05)); bar = N.m("MULTIPLY", N.ramp(N.m("SINE", N.m("MULTIPLY", wob, 210)), -.1, .35), N.ramp(t, .56, .70))
        c = N.mix(srgb("dfe6e2"), srgb("8fb8bb"), N.ramp(t, .30, .52)); c = N.mix(c, srgb("1f7f86"), N.ramp(t, .50, .64)); c = N.mix(c, srgb("0f3340"), N.m("MULTIPLY", bar, .85))
        set_("Base Color", c); set_("Roughness", .24); return mat
    if kind == "thread": set_("Base Color", col); set_("Roughness", .7); return mat
    wool, cloth, rubber, hairy, flesh = kind == "knit", kind in ("oil", "oil2", "hat", "patch", "vest"), kind in ("glove", "boot", "sole", "bootband", "cap", "goggle", "flipper", "rib"), kind in ("beard", "brow", "pom"), kind in ("skin", "nose", "tongue")
    n = None
    if wool:
        t = N.attr(); ang = N.m("ARCTAN2", N.attr("cy"), N.attr("cx")); plain = N.m("GREATER_THAN", t, 5)
        cols = {"sweater": 88, "beanie": 44, "beaniecuff": 40, "scarf": 40, "scarftail": 26}.get(part, 26); u = N.m("MULTIPLY", ang, cols / (2 * math.pi))
        saw = N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", u), .5))                      # 0 in the rib, .5 in the groove
        v = N.m("ADD", N.m("MULTIPLY", t, 95), N.m("MULTIPLY", saw, 1.3))                # stitches make a V
        st = N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", v), .5))
        w = N.m("SINE", N.m("MULTIPLY", N.m("ADD", t, N.m("MULTIPLY", saw, .008)), 2 * math.pi / own("period")))
        col = N.mix(srgb(own("knit")), srgb(own("stripe")), N.m("MAXIMUM", plain, N.ramp(w, -.05, .05)))
        rib = N.ramp(saw, .50, .26); loop = N.ramp(st, .5, .2)
        height = N.m("MULTIPLY", rib, N.m("ADD", .72, N.m("MULTIPLY", loop, N.m("SUBTRACT", .28, N.m("MULTIPLY", plain, .28)))))
        n = N.bump(height, .0032, .9); col = N.mix(N.mix(col, srgb("1c1420"), .42), col, N.ramp(height, .05, .60))
    base = col
    # Broad hand-painted tone: few, soft changes instead of blotches all over.
    tone = N.noise(5.5, 2, N.scale((1, 1, .7)), .5, .6)
    base = N.mix(base, N.mix(base, srgb(HERO["deep"]), .34), N.ramp(tone, .52, .26, 0, .45)); base = N.mix(base, N.mix(base, srgb("ffe6a0"), .30), N.ramp(tone, .48, .76, 0, .45))
    brush = N.noise(38, 2, N.scale((1, 1, .3)), .5, 1.2); base = N.mix(base, N.mix(base, srgb("ffe6a0"), .10), N.ramp(brush, .44, .72, 0, .4))
    if part == "skin":
        t = N.attr(); base = N.mix(base, srgb(HERO["cheek"]), N.ramp(t, 1.15, .20, 0, .62))
        vv = N.n("ShaderNodeTexVoronoi"); N.put(vv.inputs["Vector"], N.pos); vv.inputs["Scale"].default_value = 95
        base = N.mix(base, srgb("a8522f"), N.m("MULTIPLY", N.ramp(vv.outputs["Distance"], .22, .13), N.ramp(t, 1.7, .7, 0, HERO["freckles"])))      # freckles on the cheeks
    if kind == "lip": set_("Roughness", .4)
    if kind == "nose": base = N.mix(base, srgb(HERO["nose_red"]), N.ramp(tone, .42, .62, 0, .55))
    if hairy:
        strand = N.noise(46, 3, N.scale((2.6, 2.6, .28)), .6, .4); base = N.mix(base, srgb(HERO["hair_dark"]), N.ramp(strand, .54, .30, 0, .55)); base = N.mix(base, srgb(HERO["hair_light"]), N.ramp(strand, .48, .72, 0, .6))
        n = N.bump(strand, .0016, .7)
    ao = N.n("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = .045; ao.samples = 16
    shade = N.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); N.put(shade.inputs[6], base); shade.inputs[7].default_value = srgb(HERO["flesh_shade"] if flesh else HERO["hair_shade"] if hairy and kind != "pom" else "7d4a45")
    N.put(shade.inputs[0], N.ramp(ao.outputs["AO"], .88, .40)); base = shade.outputs[2]
    ed = N.n("ShaderNodeAmbientOcclusion"); ed.inside = True; ed.inputs["Distance"].default_value = .012; ed.samples = 16
    edge = N.ramp(ed.outputs["AO"], .66, .36)
    if cloth or rubber or kind in ("strap", "band"):
        worn = N.m("MULTIPLY", edge, N.ramp(brush, .38, .60, .15, .9)); base = N.mix(base, N.mix(base, srgb("ffe9b0"), .45), worn)
        dirt = N.m("MULTIPLY", N.ramp(N.noise(13, 5, None, .65), .50, .68), N.ramp(z, .60, .22, .10, .75)); base = N.mix(base, srgb("5b452f"), N.m("MULTIPLY", dirt, .7 if kind != "sole" else .9))
    if kind == "hat":                                        # rows of stitching round the brim
        t = N.attr(); row = N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", N.m("MULTIPLY", t, 13)), .5)); on = N.m("MULTIPLY", N.ramp(row, .12, .03), N.m("GREATER_THAN", t, .74))
        base = N.mix(base, srgb("b8690c"), N.m("MULTIPLY", on, .75)); n = N.bump(N.m("SUBTRACT", 1.0, on), .0016, 1.0)
    if kind == "teeth": base = N.mix(base, srgb("c79a4e"), N.ramp(N.noise(40, 2), .52, .70, 0, .45))
    n = N.bump(N.noise(9 if cloth else 30, 3), .0030 if cloth else .0004, .5, n) if n else N.bump(N.noise(9 if cloth else 30, 3), .0030 if cloth else .0004, .5)
    set_("Normal", n); set_("Base Color", base)
    set_("Roughness", N.ramp(brush, .3, .7, *((.36, .50) if cloth else (.30, .46) if rubber else (.88, .95) if wool else (.62, .74) if hairy else (.25, .30) if kind in ("tongue", "teeth", "mouth") else (.44, .54))))
    if flesh: set_("Subsurface Weight", .15); set_("Subsurface Scale", .010); set_("Subsurface Radius", (1, .4, .25))
    return mat
