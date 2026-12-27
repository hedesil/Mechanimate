"""Vectors, matrices and timing curves. Metres, degrees, Z up, front towards -Y. `frame` is adapted from AnyMachine (MIT, see LICENSE-THIRD-PARTY)."""
from math import cos, exp, log1p, pi, radians, sin
import numpy as np
from mathutils import Matrix, Vector

FPS = 24


def V(*a):
    return Vector(a)

I4 = Matrix.Identity(4)
SM = Matrix.Diagonal((-1, 1, 1, 1))
ZAX = V(0, 0, 1)


def T(*a):
    return Matrix.Translation(a[0] if len(a) == 1 else a)



def Rx(d):
    return Matrix.Rotation(radians(d), 4, 'X')



def Ry(d):
    return Matrix.Rotation(radians(d), 4, 'Y')



def Rz(d):
    return Matrix.Rotation(radians(d), 4, 'Z')



def frame(o, x=None, y=None, z=None):
    if x is None:
        x = y.cross(z)
    if y is None:
        y = z.cross(x)
    if z is None:
        z = x.cross(y)
    m = Matrix.Identity(4)
    for i, a in enumerate((x.normalized(), y.normalized(), z.normalized())):
        m[0][i], m[1][i], m[2][i] = a
    m.translation = o
    return m



def facing(o, n, up=ZAX):
    """Frame whose local z looks along n, local y is up as far as possible, local x is the viewer's right."""
    n = V(*n).normalized()
    x = up.cross(n).normalized()
    return frame(V(*o), x=x, z=n, y=n.cross(x))



def soft(x, k=5.0):
    return k * log1p(exp(x / k)) if x / k < 30 else x



def over(x, a, k=4.0):
    """How far x is past a, with a soft beginning; 0 at x = 0."""
    return max(0.0, soft(x - a, k) - soft(-a, k))



def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)



def jerk(x):
    x = min(1.0, max(0.0, x))
    return x ** 3 * (10 - 15 * x + 6 * x * x)



def dip(t, t0, tau):
    """0..1 pulse after a landing at t0."""
    x = max(0.0, (t - t0) / tau)
    return x * np.exp(1 - x)



def mixm(a, b, w):
    m = a.to_quaternion().slerp(b.to_quaternion(), w).to_matrix().to_4x4()
    m.translation = a.translation.lerp(b.translation, w)
    return m



def curve(fn, n):
    return np.array([fn(i / FPS) for i in range(n)])



def spring(x, hz, damp):
    """A mass on a spring that follows x: gives torso, arms and wings their delay and overshoot."""
    w, y, v, out = 2 * pi * hz, x[0], 0.0, [x[0]]
    for a, b in zip(x[:-1], x[1:]):
        for k in range(16):
            v += (w * w * (a + (b - a) * (k + 1) / 16 - y) - 2 * damp * w * v) / (16 * FPS)
            y += v / (16 * FPS)
        out.append(y)
    return np.array(out)



def smooth(x, sigma):
    """Gaussian blur over time, sigma in seconds."""
    r = int(4 * sigma * FPS) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / (sigma * FPS)) ** 2)
    return np.convolve(np.concatenate([np.full(r, x[0]), x, np.full(r, x[-1])]), k / k.sum(), 'valid')



def sway(c, tau):
    """Path of a balanced body whose feet carry it at c (inverted pendulum): it moves before the foot lifts."""
    r = int(6 * tau * FPS)
    k = np.exp(-np.abs(np.arange(-r, r + 1)) / (tau * FPS))
    return np.convolve(np.concatenate([np.full(r, c[0]), c, np.full(r, c[-1])]), k / k.sum(), 'valid')

