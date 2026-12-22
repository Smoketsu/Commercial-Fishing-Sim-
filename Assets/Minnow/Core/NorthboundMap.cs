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
            "7d1ZcuNIlkDRtwvfFiw+ej2xg9xvVn10W1dmpURhhk+PPNeszCpDAnEIUQ6Hc1DEtf7nryJZWd3LXyVlZ4MndS/LrPBlvbUv7m5Qu3vsCUrK3oUvS054VnfWx0na30tubu6s7of3997mz90Pf1A3N7"+
            "/hfjylrDFFve5+PBeuMre+7H48ia9zUdDjZ1zbHdfdt3bz61t1LsN6PDTru4N7Jvcyr3tpPpo0GE/2R5Slkrv2eWd3CN8/w5f/9OX7v/3HzZ/a9m2cPtvvT2ZKeYWXzX1emCqUC/CNW9p1/63+o1kt"+
            "3P892A3dJam7wfEuOd0lp7twP2LfGgf/biCbm5ub++PdG9cOGdyR1R3cna4auKu6S073afhs7j9uH+/I4b63XjPcHdzc7dzflySzussU7uW6u0wwDi6j3OXa4v0s7pLTXT7CveR0LxndT9YhGrlLVn"+
            "fh7usu3H3dJau7ZHUXx3vHXZI+vkvS8aQkPe+UpPMT7r7z2JruyOmOj3RHDvfTdbZB7uDmTuYuWd3lkTvH/CTMqz54/s3t8c3Nzc19wv1HTvcfadwtXoDHzT3LvIr7Pdx+L7u6I6c7cro7rH+Pdz9Z"+
            "Z1vf9214v3XN9YfoXXjH9dj1EaHyQ4ibu6L7ynXan1/q6n64/j3OvXBzc3Nzc3Nzc3Nzp3Q3WhVq7Y4p3atv+PjqDm7uvO6Y3B3Hn685g/vKOtvP5+oO3a+3M2R98KS7bKrvybu7139Vpndv/eEI7j"+
            "a/l53dx5+PPIH70vr3TO4bn0cdydwlp7vkdBdubm7jyaeP39evdxrOv5u6G17vtHW3u75s7Z5iXfOJe6rj/eefa/A/dh4ny0B32frWE+wz8NfvfeJ+WbA6qbk1nvz45nXfSff3FcKTnDvuny88W+ed"+
            "dS9fV2SHuZfL7m9/EOa+u/Q+3qWKu8zmPllZb2vMu+COEe7Ln151/m/xzuWOt3cvU7iX6+7I6g7uFu4lg3u5wP4ys7rt/vs24tvNlcvvlro0j/1nT4eHde/5li/Gy+zL89iXPX3ZYGXPZeumvn15Y+"+
            "OB7v0LoogB7mvVuI0R7iZ/d/kj3PP8HffL15czuBfu2d3LBOPgcse9PGQ/hy/33MtD9lP4ctd9QvDlq5ubVfnx3XSvT6Wvz2r7u5v03u4LV5czuSOnO3K6Y0Z3yeouWd07iypnznj53MHNzc194I6c"+
            "42DS805w93E3mZ80uo8Hs+3H7s2hqFzq6jPDT68bYqx7mdr9c2/L0+viHu7DX6Yp3TcQn+gupRK8r7uUWvA27qX18V46u6Pfw4Sbm5ub23mn2nm+r7uUWvBbhhzuW1uNdwc3N3cGd9JxMOt5h5ubm5"+
            "ubm9t1sfVvbu6p3J535fZ88XzPF0fr+Ul80LzK+rf1QW5u69/Wv61DcFv3se5jHYKbm5vb6wcTnC+d5/1ecnPXcx/eiXNbjnXHXfZod9xkd17/7uquuM7W0x3c87ujtTu453e3e3g3fYC3PF3WPGFW"+
            "d1f8bIiu5/manw1R2b1c+ubT3SJco7RgX7vVe+7xcedyx6A7/my3q+Pg/O6N8Xt29+Z5h5ubm5ubmzv9eT7tvGqi+XckZeeABzc3t+Hkw4dv62yp3APv62334J9T1edJ5nY/fGZm64Zaux8/pdTkUq"+
            "ufu/edruSufK9nd9d97Ucfd/3XrHRxR053cHNzc9c6z0/irvP36Ae4q96HMe74WHdkdQc39ye7lxmH72cj4bJMPA62WGfrx667rtnZ3fT5Gm5ubm5ubm5ubm5ubm5u7oTuyp8V0Nc9N3zHXbi5udO6"+
            "l5zuhfuz3W8+P5nMHdzc3NwV4BncS1b302v/pOxIyo6k7EjK5ubm5k7v/vXr1yN3ZHXHzO4lq3vJ6l6yupe8Vw4+/2Q8fFlywrlbjSfc3Nzc7+l23uH2e8nNzT3k8vYkZKT7yTOSA92HT6WuPe+awL"+
            "3+fPFwd9xzx3u5Yy731gNl4ILVOff6b2bM7y7cn+1euOcawHfcQ9e/n7gXbu7j8+X87sjpjnd3d7Tfdg9+iv6ue/BrOe5e74x+WTI398e7S1Z3uTAKTjIQ1l8M/Wz3PcIMb4e5I5jjbTxby9ptFvtH"+
            "xs39se5lSQlflpTwZckIXxLk9d8r/Wf+/PU/GsJrs7/XDt6UXRH+lu6VVfTT+x7oXmef3Pk49xb73N6HubfZZ3ZfSls493u7S1Z3Gene2v8/X9h1n9i+zji4Dvj90vLlHu25z2z/eFV0211e91sudm"+
            "77eNDRHi/yf1/ZPirCO7ojKsKfsa9sf5L3Zfsf/3r6gHWJm/u6O7i7srm5ubkbuH//+LeJh+9Y+dqPqdrvyd0zxz3WHUnZTdzn1n+mc59dt5rMfX69jZt7evePyUAO98/JVx/3xlJEXF8cvO5e6ri3"+
            "FgjPPpavu5f77Nj44rllyafuhTu3u+R0f19LP7jBMe5Y+eLLUwBHNzjW/XvdvXtq+vb9zcbBo+dK1t0nbvLueaeS+/YV1M3z/Ej377/cd+ZVT06X9Weyvdwxuzu4u17vcHd1n3qWnpubexJ3F3gDdp"+
            "eRsPboPfuTDu/oDu6ubG7uU+7g7srm5j7ljqRsbu5T7kjK5u7sjqTsC+67L+O8ul1d992X+17frqq73Hyd8o3toiL8yjvPHm4XFd3X3jL3bLt3d8f13Z+F39ku3t4db+u+O3pW2dX7uWMed0TTA373"+
            "lF33cF8/DK3cEU0P+N25Xe3DffEW706m67PjCuDuVcDvBu44Lbh7/fK7CXuKy7XICb/52RBJ2aPh8XHuSMoeCo+c8MjpjkgJj0gJjw92R1J2f3hESnh8vDuSsnvCI1LCI3rA796lze0i2sMbXM9HtI"+
            "e3WD+J9vAW61XR3t1ifTCiPbyBO6I9vMH6d0QHeH13RA94dXdEF3htd3Sovjv6VNsdMQ7+YByM6Aiv544YCL9/no+RDZ1h97qoSMqeAD7ZJVkXedJDHikfLCl/LecZUZKOg2nPOw/mJznkMWVJ2Ufw"+
            "mLic6m15JCin+mDlNo88cpVT3X+JQZIkSZIkSZIkSZIkje3//2rd3/+vvH7x//637PTXt7zcXunk/vaH916+cuRe36q015ct+N//sOve2qq7u/z49z339lbd3Sf/RuSLe6XI6Y6c7i4jyq5/WvfBgZ"+
            "/dHdzj3SfO8zO649gd3B4n3FnchZv7nd0lq7twe5xM7o79idXetH3oCTN24XuXG/1XC8/PZCc53JsLTvvHe/MXYxQ8zrq3fk5j3HHFHWPR990xmF3BHdzc3Nxv5j6YD87qPlof3PlBTetehXNzc3Nz"+
            "c3Nzc3Nncgc3Nzc3N/fnuiOrO7i5ubkfsb/v/kA83L35bPUJdkzwEo6fuz9mcz+Cv3zx17e4ublncCcdTyY+7+y55zvPLwdtftOXL8zoPtO4x8m65J57IPziD2N76t4XfvVRtD935+becJes7pLBfW"+
            "Z6w13dPQbO3fdx8q8vfbA7crojkXvMO2GqHm9ubm7jYK1xMNN5Z9AbR9/AXe64R71Tt7q7ON4N3cPe0P3AvYx7lDx0l5zuMod7/Wp550J6YvfuEsC87v21i2ndB4su3B/pLtweJ7fcG4wyv3v3s2W5"+
            "+7qXrO4lq/vaCxC4uadyL3XY/d1LFfYA90/5gxeQdXVXfOHbGHeC4727SDKF+19r698HaztXnI3ch5qD8WR94x+XGG3Ee/CLs6r1edUk7jLwz9g8cEdOd8zmfvZAyOruFTc3Nzd3WbsHX/4ppuyLa/"+
            "WvG4YkSZLerjNT6Rkn4aVeWd1d71FSd8npLjndhZubm5ub2/nyfecn5rGDrih29nabOfp5lGTP9kiSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEl6t7J+9Ak3N3fWESXrUJh1DOfm5ubm5v54t3mVeSw3"+
            "Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc398e5I6s7uLnf2b3Djwyl/UPLWf8+NDc3N/eHu9/mdJl3OjUjPyk7krK5ubm5ubmd582rpoNzc3NzT+vudAebuEtWd8nqngo+lTu4ubm5uTOeL6"+
            "ufeLrNHHPOB6uv/Eznjpzu4ObmTu0uWd0lq7twf6i7ZHWXrG7XadzcrucHuF3Pc3PP5Y5Ovf8rfpKyva6AOx2cm5ubm5ubm5ubm5ubm/td3WWEu8Jd5O7sLnXZ/dylKruju25Z3eX8Pudyl81bfv3C"+
            "ZO4+p6ik7HHwvtOPedjc3I3cP896KdzNbqStu+WtfIL76r7nc0dHd3943VGpG7z2cMr9We7I6h47FMbO534eu09s33ApsSwvfb2kPbGGtLt9yyXQ1/323v72Y+TlcF1eGrm7/VP3r29dd9/dvom7x/"+
            "Z3l2R3j9f5jrfn5h7nXh/Hzne8/ZTuH+fLHO5lOYZP6F6WE/Ak7h+3U+MMOcJdY9l+iLvC0yRj3BWel/oxn/v3t6Z1/7geyeJ+jZube2PXm3dkGvfZ26zvjifu8zdZ/Xy5Ae/gbrIc2N4d3EfuH9+f"+
            "w/1zg7HutR2uuFe+78KBaOremw/uzCJPjVBN3dHOXbi5b7gbLOKvuaO6uwn81R0N3C3gL+547l4mcJfx7vXb2XeXnO4786qyDHbfnMdy7zm2x8EypbscnXeqXhe7nnc93/n6suPju6a73XjS1P3PP/"+
            "37pcfjN3cN95P12KHuB+vfY91jn+ce4S61R+9e7nrTk87uws3Nzc3NXcPd5f0k49zTzas6vXtnjLvNdfHWXsqU7rKNm+3RHd73P5P77j07e8tt3Hd/Jtduu7r77oPp8o23Y9//aP72p8uD2737C9d8"+
            "etLbXboc7vufwsB93318Y53ckiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJ0pjKt7g7upM+TpI+voObm5v7I92Fm5ubm5ubm5ubO/MqRMHm5ubm/gh3mc"+
            "99eD+G/4C4ublTucvRVrO6y8FG3Nzv7C5Z3SWr+2fc7+m+NWDM7i6X2ZO4y1X2LO6fkFJyuC82nzvB8d6FzOs+cMzl/menR4yVL4883qcP32QLcxMOD9ySJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmS"+
            "JEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmS8lZe6r39p7nj6W4Hsbm5ubm5n+036XmnlDlO9I/Z3eDV3Z3w3Nzc3Nzcadybt5"+
            "bNHVndwc3NzV1tf1ndkdUd3Nzc3B8+DnI7z3Nzu27g5uauyK62QMjdyV1yuksO97jnG7i5uedz173X3Nzc3JIkSZIkSZIkSZIkSZIkSZIkSZIkSZIkSerR/wI=";
    }
}
