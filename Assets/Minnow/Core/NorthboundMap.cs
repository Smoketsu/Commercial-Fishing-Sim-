namespace Minnow
{
    // Written by Tools/Northbound/R6/DeckMap.py from the real ship. Do not edit by hand.
    // Raw deflate of [layer, along, across] bytes, highest footing first. Byte 0: nobody can stand here.
    // 1-249: footing at byte * 0.05 -4 m. From 250: on stair ramp (byte - 250).
    static class NorthboundMap
    {
        public const int Layers=3,Long=684,Wide=184,Ramp=250; // Size of the grid, and the first ramp byte.
        public const float Cell=0.05f,Side=-4.6f,Low=-4f;     // Cell size, port edge and height of byte 0, metres.
        // One row for each stair: metres forward of the transom and height at its foot, then at its head.
        public static readonly float[,] Ramps={
            {8.83f,0f,6.353f,3.15f},
            {8.885f,-2.85f,6.66f,0f},
            {29.79f,-2.85f,27.05f,0f}
        };
        public const string Data=
            "7d1bcutGlkDRM4ucFsIfPZ47A8/XVR/d0eVblii8ka9Drh1REeUrgViEoEQiSUkR1/qfv4tkZXUvf5eUnQ2e1L0ss8KX9dY+uLtB7e6xJygpexe+LDnhWd1Zz5O035fc3NxZ3Q+f773Nn7sffqFubn"+
            "7D/XhKWWOKet39eC5cZW592f14El/npqDH17i2O667b+3mj2/VuQ3rcWrWdwf3TO5lXvfSfDRpMJ7sjyhLJXft687uEL5/hS//6cvnf/uPm1+17cc4fbXfn8yU8govm/u8MFUoF+Abj7Tr/q3+s1kt"+
            "3P892A3dJam7wfEuOd0lp7twP2LfGgd/N5DNzc3N/fHujXuHDO7I6g7uTncN3FXdJaf7NHw295+3j3fkcN9brxnuDm7udu7vS5JZ3WUK93LdXSYYB5dR7nJt8X4Wd8npLh/hXnK6l4zuJ+sQjdwlq7"+
            "tw93UX7r7uktVdsrqL473jLknP75J0PClJrzsl6fyEu+88tqY7crrjI92Rw/10nW2QO7i5k7lLVnd55M4xPwnzqg+ef3M7v7m5ublPuP/M6f4zjbvFG/C4uWeZV3G/h9v3ZVd35HRHTneH9e/x7ifr"+
            "bOv7vg3vt665forehXdcj10fESqfQtzcFd1X7tP++lJX98P173HuhZubm5ubm5ubm5s7pbvRqlBrd0zpXv2Bj6/u4ObO647J3XH8+zVncF9ZZ/v5Wt2h+/VxhqwPnnSXTfU9eXf3+rfK9O6tPxzB3e"+
            "b7srP7+PcjT+C+tP49k/vG76OOZO6S011yugs3N7fx5NPH7+v3Ow3n303dDe932rrb3V+2dk+xrvnEPdXx/uuvNfifO+fJMtBdtj71BPsM/PVzn7hfFqxOam6NJz8+ed130v19hfAk54775xvP1nln"+
            "3cvXFdlh7uWy+9sfhLnvLr2Pd6niLrO5T1bW2xrzLrhjhPvyb686/7d453LH27uXKdzLdXdkdQd3C/eSwb1cYH+ZWd12/36M+PZw5fJPS12ax/6zp8PDuvd6yxfjZfbleezLnr5ssLLnsvVQ3z68sf"+
            "FA9/4NUcQA97VqPMYId5O/u/wR7nn+jvvl+8sZ3Av37O5lgnFwueNeHrKfw5d77uUh+yl8ues+Ifjy0c3Nqnz5brrXp9LXZ7X93U16b/eFu8uZ3JHTHTndMaO7ZHWXrO6dRZUzV7x87uDm5uY+cEfO"+
            "cTDpdSe4+7ibzE8aPceD2fZj9+ZQVC519ZXhp/cNMda9TO3+ubfl6X1xD/fhN9OU7huIT3SXUgne111KLXgb99L6eC+d3dHvNOHm5ubmdt2pdp3v6y6lFvyWIYf71lbj3cHNzZ3BnXQczHrd4ebm5u"+
            "bm5nZfbP2bm3sqt9ddub1ePN/rxdF6fhIfNK+y/m19kJvb+rf1b+sQ3NZ9rPtYh+Dm5ub2/sEE10vXed+X3Nz13IdP4tyWY91xlz3aHTfZnde/u7orrrP1dAf3/O5o7Q7u+d3tTu+mJ3jLy2XNC2Z1"+
            "d8XfDdH1Ol/zd0NUdi+XPvl0twjXKC3Y1x71nnt83LncMeiJP9vt6jg4v3tj/J7dvXnd4ebm5ubm5k5/nU87r5po/h1J2Tngwc3NbTj58OHbOlsq98Dnets9+OtU9XWSud0PX5nZeqDW7scvKTW51e"+
            "rn7v2kK7krP+vZ3XXf+9HHXf89K13ckdMd3Nzc3LWu85O46/w9+gHuqs9hjDs+1h1Z3cHN/cnuZcbh+9lIuCwTj4Mt1tn6seuua3Z2N329hpubm5ubm5ubm5ubm5ubO6G78u8K6OueG77jLtzc3Gnd"+
            "S073wv3Z7jefn0zmDm5ubu4K8AzuJav76b1/UnYkZUdSdiRlc3Nzc3+8O7K6wwF3huefoaSdEW7ak7qXJSV8WXLCubm5ubm5ubm5ubm5p3I/WH4a6X7yiuRA9+FLqWuvuyZwr79ePNwd99zxXu6Yy7"+
            "11ogxcsDrnXv/OjPndhfuz3Qv3XAP4jnvo+vcT98LNfXy9nN8dOd3x7u6O9tvuwS/R33UPfi/H3fud0W9L5ub+eHfJ6i4XRsFJBsL6i6Gf7b5HmOHHYe4I5vgxnq1l7TaL/TO9sMPN/THuZUkJX5aU"+
            "8GXJCF8S5P3fK/1n/vz1PxrCa7O/1w7elF0R/pbulVX00/se6F5nn9z5OPcW+9zeh7m32Wd2X0pbOPd7u0tWdxnp3tr/Px/YdZ/Yvs44uA749dLy5Rntuc9s/3hVdNtdXvdbLnZu+3jQ0R4v8n9d2T"+
            "4qwju6IyrCn7GvbH+S92X7H/96+oB1iZv7uju4u7K5ubm5G7h//fi3iYfvWPnYj6nar8ndM8c91h1J2U3c59Z/pnOfXbeazH1+vY2be3r3j8lADvfPyVcf98ZSRFxfHLzuXuq4txYIz57L193LfXZs"+
            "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";
    }
}
