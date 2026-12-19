"""Southbound, looking to starboard. World coordinates in metres."""
import numpy as np
from math import sin,cos,pi

def ease(t,a,b):
    s=min(1,max(0,(t-a)/(b-a)))
    return s*s*(3-2*s)

def pilot(t):
    # Fixed station, with the sightline panning independently of the boat.
    v=lambda *a:np.array(a,'f')
    heading=pi
    roll=.021*sin(1.48*t+.7)+.012*cos(2.28*t)
    pitch=.009*cos(1.98*t)+.004*sin(2.61*t)
    y=.80+.059*sin(1.98*t)+.026*cos(1.28*t)
    hull=v(-66,y,133-6.1*t)
    right=v(cos(heading),0,-sin(heading))
    bow=v(sin(heading),0,cos(heading))
    up=v(0,1,0)
    fwd=bow*cos(pitch)+up*sin(pitch)
    roof=up*cos(pitch)-bow*sin(pitch)
    basis=np.array([right*cos(roll)+roof*sin(roll),roof*cos(roll)-right*sin(roll),fwd])
    pan=.46+.66*ease(t,1,6)+.46*ease(t,6,12)-1.32*ease(t,15,24)
    eye=hull+v(.155*sin(pan),1.63-.055*sin(pan),2.57+.073*cos(pan))@basis
    look=heading+pan
    return hull,basis,eye,eye+v(sin(look),.035+.046*sin(pan),cos(look))
