"""Everything that shape.py needs: `from mechaforge.kit import *`."""
from math import atan2, cos, degrees, hypot, pi, radians, sin, sqrt
import bmesh
from mathutils import Matrix, Vector
from .machine import *
from .mathkit import *
from .parts import JOINTS, PARTS, Pal, chips, joint, part
from .shapes import *
from .skeleton import REST
from .surfaces import twice, whole, Surface, along, curve_through, dome, form, hull, oval, panel, tint, wrap
from .joints import barrel, cheek, core, gaiter, lug, saddle, socket, telescope, wedge, wheel
