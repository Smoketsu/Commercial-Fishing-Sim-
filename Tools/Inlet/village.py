# Camera path for the comparison reel, in metres. Identical first shot on both revisions.
def village(t,vec):
    if t<8:
        u=max(0,t-3)
        return vec(-50-2.4*u,3.6-.25*u,-20-2*u),vec(-65,9-.45*u,-66),40
    if t<13:
        u=t-8
        return vec(-52-2.08*u,2.48,-41-.8*u),vec(-76-u*1.69,5.7,-66),32
    if t<26:
        u=t-13
        return vec(-11.97-.10*u,2.21+.045*u,-92.05+.031*u),vec(-13.85,1.77,-94.43),43
    if t<32:
        u=t-26
        return vec(-10.52-.19*u,2.04+.137*u,-82.98+.18*u),vec(-12.7,1.76,-85.31),40
    if t<38:
        u=t-32
        return vec(-12-u*1.55,2.4+.18*u,-52-.64*u),vec(-34,4.2,-70),37
    if t<44:
        u=t-38
        return vec(-87+1.87*u,2.2,-30-1.7*u),vec(-66+u*.84,6.05,-65),35
    u=t-44
    return vec(8-u*1.68,3.2-.24*u,-68-u*1.45),vec(-17,4,-94),41
