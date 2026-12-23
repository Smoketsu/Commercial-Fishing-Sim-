"""Hand-painted surfaces for every sculpted part, as Blender materials that bake.py turns into textures.

Skin and hair are painted almost white: the game multiplies in the chosen skin tone and hair colour."""
import math
import bpy

FLESH, HAIR = ("skin", "nose"), ("beard", "brow")            # kinds of surface that the game tints
# Colour of each kind of surface. "<kind> <part>" dyes one part only.
DYES = dict(skin="ececec", nose="ecb4b6", beard="d8d8d8", brow="cfcfcf", oil="ee9d10", oil2="d9820c", hat="f2a412", patch="c9731a", strap="5d4030", knit="efe6d0", stripe="24507e",
            glove="1f8f8c", boot="8c5230", bootband="e8d9b4", sole="d8c394", metal="d9a441", gold="e6ab35", band="7a3b24", thread="fff0c4", mouth="5a1418", tongue="d65a62", teeth="f8f0da",
            pom="f4ead6", vest="f0531e", vestband="20242c", strapband="20242c", cap="23262e", goggle="f6c51e", glass="2c6f86", flipper="22b0b8", rib="127a86", navy="1f2f55", white="f3ede0", gloss="17181d",
            duck="f8c81c", beak="ef6a1c", ice="dff2fa", grip="f0641e", coat="e8b21a", coat2="c98f12", shirt="d8364a", shorts="c8b07a", button="f4ead0",
            period=.098, freckles=.65, print1="fff1dc", print2="f7b52c", print3="2f8f5c",
            **{"stripe beanie": "c8322a", "stripe beaniecuff": "c8322a", "period beanie": .110, "metal badge": "e6ab35"})


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


class Nodes:
    def __init__(s, mat):
        mat.use_nodes = True; s.t = mat.node_tree; s.b = s.t.nodes["Principled BSDF"]; s.mat = mat
        s.pos = s.n("ShaderNodeAttribute", attribute_name="place").outputs["Vector"]      # where the sculpt has this point, however the object is moved
    def n(s, kind, **kw):
        x = s.t.nodes.new(kind)
        for k, v in kw.items(): setattr(x, k, v)
        return x
    def put(s, sock, v):
        if hasattr(v, "links") or isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sock)
        else: sock.default_value = v
    def m(s, op, a, b=0.0, c=None):
        x = s.n("ShaderNodeMath", operation=op); s.put(x.inputs[0], a); s.put(x.inputs[1], b)
        if c is not None: s.put(x.inputs[2], c)
        return x.outputs[0]
    def scale(s, v):
        x = s.n("ShaderNodeVectorMath", operation="MULTIPLY"); s.put(x.inputs[0], s.pos); x.inputs[1].default_value = v
        return x.outputs[0]
    def noise(s, scale, detail=3, vec=None, rough=.5, warp=0.0):
        x = s.n("ShaderNodeTexNoise"); s.put(x.inputs["Vector"], vec or s.pos); x.inputs["Scale"].default_value = scale; x.inputs["Detail"].default_value = detail
        x.inputs["Roughness"].default_value = rough; x.inputs["Distortion"].default_value = warp
        return x.outputs[0]
    def ramp(s, v, lo, hi, a=0.0, b=1.0):
        x = s.n("ShaderNodeMapRange"); s.put(x.inputs[0], v)
        for i, k in enumerate((lo, hi, a, b)): x.inputs[i + 1].default_value = k
        x.interpolation_type = "SMOOTHSTEP"
        return x.outputs[0]
    def mix(s, a, b, t, kind="MIX"):
        x = s.n("ShaderNodeMix", data_type="RGBA", blend_type=kind); s.put(x.inputs[0], t); s.put(x.inputs[6], a); s.put(x.inputs[7], b)
        return x.outputs[2]
    def attr(s, name="t"): return s.n("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]
    def bump(s, h, dist, strength=1.0, normal=None):
        x = s.n("ShaderNodeBump"); s.put(x.inputs["Height"], h); x.inputs["Distance"].default_value = dist; x.inputs["Strength"].default_value = strength
        if normal: s.put(x.inputs["Normal"], normal)
        return x.outputs[0]


def surface(kind, part, dyes=None, tint=None, worn_low=True):
    """Material for one part. kind: what it is made of. dyes: this outfit's changes to DYES. tint: preview only, the skin or hair colour the game would multiply in.
    worn_low: dirt gathers towards the deck; off for headgear."""
    D = {**DYES, **(dyes or {})}; own = lambda k: D.get(k + " " + part, D.get(k))      # a part's own dye, or the outfit's
    mat = bpy.data.materials.new(part); N = Nodes(mat); b = N.b.inputs; set_ = lambda k, v: N.put(b[k], v)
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
    if kind in ("glass", "ice", "gloss", "button"): set_("Base Color", col); set_("Roughness", .08 if kind != "button" else .3); return mat
    if kind == "thread": set_("Base Color", col); set_("Roughness", .7); return mat
    wool, cloth, rubber, hairy, flesh = kind == "knit", kind in ("oil", "oil2", "hat", "patch", "vest", "coat", "coat2", "shirt", "shorts", "navy", "white"), kind in ("glove", "boot", "sole", "bootband", "cap", "goggle", "flipper", "rib", "grip", "duck", "beak"), kind in ("beard", "brow", "pom"), kind in ("skin", "nose", "tongue")
    n = None
    if wool:
        t = N.attr(); ang = N.m("ARCTAN2", N.attr("cy"), N.attr("cx")); plain = N.m("GREATER_THAN", t, 5)
        cols = {"sweater": 88, "beanie": 44, "beaniecuff": 40, "scarf": 40, "scarftail": 26, "johns": 60}.get(part, 26); u = N.m("MULTIPLY", ang, cols / (2 * math.pi))
        saw = N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", u), .5))                      # 0 in the rib, .5 in the groove
        v = N.m("ADD", N.m("MULTIPLY", t, 95), N.m("MULTIPLY", saw, 1.3))                # stitches make a V
        st = N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", v), .5))
        w = N.m("SINE", N.m("MULTIPLY", N.m("ADD", t, N.m("MULTIPLY", saw, .008)), 2 * math.pi / own("period")))
        col = N.mix(srgb(own("knit")), srgb(own("stripe")), N.m("MAXIMUM", plain, N.ramp(w, -.05, .05)))
        rib = N.ramp(saw, .50, .26); loop = N.ramp(st, .5, .2)
        height = N.m("MULTIPLY", rib, N.m("ADD", .72, N.m("MULTIPLY", loop, N.m("SUBTRACT", .28, N.m("MULTIPLY", plain, .28)))))
        n = N.bump(height, .0032, .9); col = N.mix(N.mix(col, srgb("1c1420"), .42), col, N.ramp(height, .05, .60))
    if kind == "shirt":                                      # big flowers and leaves, larger than good taste allows
        v = N.n("ShaderNodeTexVoronoi"); N.put(v.inputs["Vector"], N.pos); v.inputs["Scale"].default_value = 9.5; v.inputs["Randomness"].default_value = .55
        d = N.n("ShaderNodeVectorMath", operation="SUBTRACT"); N.put(d.inputs[0], N.pos); N.put(d.inputs[1], v.outputs["Position"])
        big = N.n("ShaderNodeVectorMath", operation="SCALE"); N.put(big.inputs[0], d.outputs[0]); big.inputs["Scale"].default_value = 9.5
        q = N.n("ShaderNodeSeparateXYZ"); N.put(q.inputs[0], big.outputs[0]); r = N.m("SQRT", N.m("ADD", N.m("MULTIPLY", q.outputs[0], q.outputs[0]), N.m("MULTIPLY", q.outputs[2], q.outputs[2])))
        a = N.m("ARCTAN2", q.outputs[2], q.outputs[0]); petal = N.m("ADD", .30, N.m("MULTIPLY", .085, N.m("COSINE", N.m("MULTIPLY", a, 5)))); leaf = N.m("ADD", .30, N.m("MULTIPLY", .24, N.m("COSINE", N.m("ADD", N.m("MULTIPLY", a, 2), 1.2))))
        edge_ = lambda size: N.ramp(N.m("SUBTRACT", size, r), -.012, .012)
        col = N.mix(col, srgb(own("print3")), edge_(leaf)); col = N.mix(col, srgb(own("print1")), edge_(petal)); col = N.mix(col, srgb(own("print2")), N.ramp(r, .115, .090))
    base = col
    # Broad hand-painted tone: few, soft changes instead of blotches all over.
    tone = N.noise(5.5, 2, N.scale((1, 1, .7)), .5, .6)
    base = N.mix(base, N.mix(base, srgb("664070" if kind in FLESH else "5a2436"), .34), N.ramp(tone, .52, .26, 0, .45)); base = N.mix(base, N.mix(base, srgb("ffe6a0"), .30), N.ramp(tone, .48, .76, 0, .45))
    brush = N.noise(38, 2, N.scale((1, 1, .3)), .5, 1.2); base = N.mix(base, N.mix(base, srgb("ffe6a0"), .10), N.ramp(brush, .44, .72, 0, .4))
    if kind == "skin":
        t = N.attr(); base = N.mix(base, srgb("e47c7a"), N.ramp(t, 1.15, .20, 0, .62))
        vv = N.n("ShaderNodeTexVoronoi"); N.put(vv.inputs["Vector"], N.pos); vv.inputs["Scale"].default_value = 95
        base = N.mix(base, srgb("bd8b73"), N.m("MULTIPLY", N.ramp(vv.outputs["Distance"], .22, .13), N.ramp(t, 1.7, .7, 0, own("freckles"))))      # freckles on the cheeks
    if kind == "nose": base = N.mix(base, srgb("cf646b"), N.ramp(tone, .42, .62, 0, .55))
    if hairy:
        strand = N.noise(46, 3, N.scale((2.6, 2.6, .28)), .6, .4); base = N.mix(base, srgb("9a8878"), N.ramp(strand, .54, .30, 0, .55)); base = N.mix(base, srgb("ffffff"), N.ramp(strand, .48, .72, 0, .6))
        n = N.bump(strand, .0016, .7)
    ao = N.n("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = .045; ao.samples = 6; ao.only_local = True
    shade = N.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); N.put(shade.inputs[6], base); shade.inputs[7].default_value = srgb("a4503c" if flesh else "94765f" if hairy and kind != "pom" else "7d4a45")
    N.put(shade.inputs[0], N.ramp(ao.outputs["AO"], .88, .40)); base = shade.outputs[2]
    ed = N.n("ShaderNodeAmbientOcclusion"); ed.inside = True; ed.inputs["Distance"].default_value = .012; ed.samples = 6; ed.only_local = True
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
    if tint: set_("Base Color", N.mix(base, srgb(tint), 1.0, "MULTIPLY"))
    if flesh: set_("Subsurface Weight", .15); set_("Subsurface Scale", .010); set_("Subsurface Radius", (1, .4, .25))
    return mat
