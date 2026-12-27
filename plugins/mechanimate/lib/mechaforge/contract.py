"""The clip contract: what the game counts on. Plain Python, used by the clips, the checks, the game data and the documentation.

The phases, frames, turns and names are the same for every machine. The metres belong to each machine: `clips.walk.contact` in mecha.json says
how far the body passes over a planted foot, and every other distance and speed keeps its share of it (class Stride)."""
from math import sqrt

FPS = 24
NODE_PATH = 'gear_rig/Skeleton3D:root'        # rig object / skeleton : bone that carries the travel
RIG = NODE_PATH.split('/')[0]

DUTY = 0.62                        # share of the Walk cycle that a foot stays on the ground
STOP_TIME = 2.0                    # seconds until the body stands still in a stop
WALK_FRAMES, IDLE_FRAMES = 73, 97  # keys; first and last are the same pose
STOP_PHASE = {'L': 0.625, 'R': 0.125}         # Walk phase at which each stop takes over
START_END = {'L': 33 / 72, 'R': 69 / 72}      # Walk phase at the last frame of each start
START_FRAMES, STOP_FRAMES = 41, 59
TURN_FRAMES = {90: 55, 180: 99}
TURN_WALK = {90: 28, 180: 62}      # frames after which a TurnWalk leaves its turn; until then both are the same

BASE = 6.3                         # metres of contact for which the speeds below and the numbers of the game are written
SHARE = 0.755                      # contact that suits a leg, as a share of thigh + shin
SUITABLE = 0.60, 0.88              # shares that a leg can walk without shuffling or overstretching


class Stride:
    """All the metres of a machine's clips, in real metres. `size` 1 is a contact of 6.3 m."""
    def __init__(self, contact, tempo=None):
        q = self.size = contact / BASE
        self.contact = contact                                # Walk: metres that the body passes over a planted foot
        self.cycle = contact / DUTY                           # metres per Walk cycle (two steps)
        self.speed = 4.4 * q                                  # m/s at which stops begin and starts end, at playback rate 1
        self.start_lag = 1.05 * q                             # metres of the first Walk step that the shorter first step of a start leaves out
        self.stop_travel = self.speed * STOP_TIME / 2
        self.start_travel = START_END['L'] * self.cycle - self.start_lag
        self.tempo = tempo or sqrt(1 / q)                     # playback rate: short legs swing faster, like pendulums

    def travel(self, clip):
        """Metres along the final direction."""
        return self.stop_travel if clip.startswith('Stop') else self.start_travel if clip.startswith(('Start', 'TurnWalk')) else 0.0


def suggested(data):
    """Contact for these legs, in the metres of mecha.json."""
    return round(SHARE * (data['limbs']['thigh'] + data['limbs']['shin']), 1)


def stride(data):
    """The Stride of a mecha.json. Without clips.walk.contact, the suggested one."""
    c = data['clips']
    contact = c['walk']['contact'] if 'contact' in c['walk'] else suggested(data)
    return Stride(round(contact * data['height'] / data['authored_height'], 3), c.get('tempo'))


def advice(data):
    """What to say about the stride of a mecha.json, or None."""
    leg, walk = data['limbs']['thigh'] + data['limbs']['shin'], data['clips']['walk']
    if 'contact' not in walk:
        return 'mecha.json has no clips.walk.contact; using %.1f, which suits legs of %.2f m' % (suggested(data), leg)
    share = walk['contact'] / leg
    if not SUITABLE[0] <= share <= SUITABLE[1]:
        return 'clips.walk.contact %.2f is %.2f of the leg (%.2f m), too %s for a good walk; %.1f would suit it' % (walk['contact'], share, leg, 'short' if share < SUITABLE[0] else 'long', suggested(data))


def character(data):
    """What to say about a machine whose way of moving nobody has chosen, or None."""
    if not str(data['clips'].get('character', '')).strip():
        return 'mecha.json has no clips.character: say in one sentence how this machine moves, and choose the numbers of clips for it. Until then it walks like the template'


def clips():
    """name -> frames, yaw (degrees, + = left) and the first foot in the air."""
    out = {'Idle': dict(frames=IDLE_FRAMES, yaw=0, lead=None), 'Walk': dict(frames=WALK_FRAMES, yaw=0, lead=None)}
    for side, s in (('L', 1), ('R', -1)):
        for a in (90, 180):
            out['Turn_%s%d' % (side, a)] = dict(frames=TURN_FRAMES[a], yaw=s * a, lead=side)
            out['TurnWalk_%s%d' % (side, a)] = dict(frames=TURN_WALK[a] + START_FRAMES, yaw=s * a, lead=side)
        out['Stop_' + side] = dict(frames=STOP_FRAMES, yaw=0, lead=side)
        out['Start_' + side] = dict(frames=START_FRAMES, yaw=0, lead=side)
    return out


CLIPS = clips()
SIDED = ('shoulder', 'upperarm', 'forearm', 'hand', 'fingers', 'thigh', 'shin', 'foot', 'toe')
PARENTS = {'root': None, 'pelvis': 'root', 'spine': 'pelvis', 'chest': 'spine', 'neck': 'chest', 'head': 'neck'}
for _s in 'LR':
    PARENTS.update({'shoulder_' + _s: 'chest', 'thigh_' + _s: 'pelvis'})
    for _a, _b in zip(SIDED[:4] + SIDED[5:8], SIDED[1:5] + SIDED[6:9]):
        PARENTS[_b + '_' + _s] = _a + '_' + _s
