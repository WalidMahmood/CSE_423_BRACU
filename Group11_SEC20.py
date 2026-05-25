try:
    from OpenGL.GL import *
    from OpenGL.GLUT import *
    from OpenGL.GLU import *
except ImportError:
    print("ERROR: PyOpenGL not installed!")
    print("Install with: pip install PyOpenGL PyOpenGL_accelerate")
    exit(1)

# NOTE: Some course setups allow ONLY the OpenGL/GLUT/GLU imports above.
# To keep this file self-contained under that rule, we avoid importing Python
# standard-library modules like math/random and provide tiny shims instead.

class _MathShim:
    PI = 3.141592653589793
    TAU = 6.283185307179586

    @staticmethod
    def _wrap_pi(x):
        # Wrap to [-pi, pi] for stable trig approximations.
        pi = _MathShim.PI
        tau = _MathShim.TAU
        while x > pi:
            x -= tau
        while x < -pi:
            x += tau
        return x

    @staticmethod
    def radians(deg):
        return float(deg) * (_MathShim.PI / 180.0)

    @staticmethod
    def degrees(rad):
        return float(rad) * (180.0 / _MathShim.PI)

    @staticmethod
    def sqrt(v):
        v = float(v)
        if v <= 0.0:
            return 0.0
        return v ** 0.5

    @staticmethod
    def sin(x):
        # 7th-order Taylor approximation (good enough for gameplay/camera).
        x = _MathShim._wrap_pi(float(x))
        x2 = x * x
        return x * (1.0 - x2 / 6.0 + (x2 * x2) / 120.0 - (x2 * x2 * x2) / 5040.0)

    @staticmethod
    def cos(x):
        # 6th-order Taylor approximation.
        x = _MathShim._wrap_pi(float(x))
        x2 = x * x
        return 1.0 - x2 / 2.0 + (x2 * x2) / 24.0 - (x2 * x2 * x2) / 720.0

    @staticmethod
    def atan2(y, x):
        # Fast atan2 approximation (returns radians). Sufficient for yaw.
        y = float(y)
        x = float(x)
        if x == 0.0:
            if y > 0.0:
                return _MathShim.PI / 2.0
            if y < 0.0:
                return -_MathShim.PI / 2.0
            return 0.0

        abs_y = y if y >= 0.0 else -y
        abs_y += 1e-12

        pi = _MathShim.PI
        if x >= 0.0:
            r = (x - abs_y) / (x + abs_y)
            angle = (pi / 4.0) - (pi / 4.0) * r
        else:
            r = (x + abs_y) / (abs_y - x)
            angle = (3.0 * pi / 4.0) - (pi / 4.0) * r

        return -angle if y < 0.0 else angle


class _RandomShim:
    def __init__(self, seed=423):
        self._state = int(seed) & 0x7fffffff

    def _rand01(self):
        # LCG: deterministic, no imports.
        self._state = (1103515245 * self._state + 12345) & 0x7fffffff
        return self._state / 2147483647.0

    def uniform(self, a, b):
        a = float(a)
        b = float(b)
        return a + (b - a) * self._rand01()

    def choice(self, seq):
        n = len(seq)
        if n <= 0:
            raise IndexError("Cannot choose from an empty sequence")
        idx = int(self._rand01() * n)
        if idx >= n:
            idx = n - 1
        return seq[idx]


# Provide module-like names used throughout the code.
math = _MathShim()
random = _RandomShim(seed=423)


def _setFogColor(r, g, b):
    # PyOpenGL accepts a Python list for glFogfv.
    glFogfv(GL_FOG_COLOR, [float(r), float(g), float(b), 1.0])


def _applyFogSettings():
    # Subtle mood fog for depth/atmosphere (no new gameplay).
    glEnable(GL_FOG)
    glFogi(GL_FOG_MODE, GL_LINEAR)
    glHint(GL_FOG_HINT, GL_NICEST)

    # Shadow reality should feel denser/closer.
    if realityState.get("current") == SHADOW_REALITY:
        glFogf(GL_FOG_START, 520.0)
        glFogf(GL_FOG_END, 2000.0)
    else:
        glFogf(GL_FOG_START, 700.0)
        glFogf(GL_FOG_END, 2400.0)

    col = realityState.get("newClearColor", [0.05, 0.05, 0.05])
    _setFogColor(col[0], col[1], col[2])

GRID_LENGTH = 600
fovY = 120

roomInfo = {
    "wallSize": 300,
    "wallThickness": 12,
    "height": 200,
    "roomSize": 600,
    # Opening width used for connections between adjacent rooms.
    # Doors are placed centered in these openings.
    "doorwayWidth": 180.0
}

ROOM_STEP = roomInfo["roomSize"]

rooms = [
    {"x": 0, "z": 0},
    {"x": ROOM_STEP, "z": 0},
    {"x": 0, "z": ROOM_STEP},
    {"x": ROOM_STEP, "z": ROOM_STEP},
    {"x": -ROOM_STEP, "z": 0}
]

playerState = {
    "x": 0.0,
    "y": 50.0,
    "z": 0.0,
    "yaw": 0.0,
    "speed": 5.0,
    "height": 30.0,
    "radiusX": 15.0,
    "radiusZ": 15.0,
    "radius": 25.0
}

mouseState = {
    "lastX": 500,
    "sensitivity": 0.15,
    "centerX": 500,
    "centerY": 400
}

# Camera:
# - Default is THIRD_PERSON so the player model is visible.
# - RIGHT mouse button toggles FIRST_PERSON (follow gun/aim direction) vs THIRD_PERSON.
# - UP/DOWN arrow keys tilt camera up/down.
cameraState = {
    "mode": "THIRD_PERSON",  # "THIRD_PERSON" | "FIRST_PERSON"
    "distance": 140.0,
    "height": 70.0,
    "pitch": 0.0,
    "pitchMin": -35.0,
    "pitchMax": 35.0,
    "pitchStep": 2.0,

    # Third-person orbit: LEFT/RIGHT arrow rotates camera around the player.
    "orbitYaw": 0.0,
    "orbitOffset": 0.0,
    "orbitStep": 3.0,
    "followStrength": 0.18
}

def _wrapAngleDeg(a):
    return a % 360.0

def _angleDiffDeg(a, b):
    """Smallest signed difference from a->b in degrees (range -180..180)."""
    return (b - a + 180.0) % 360.0 - 180.0

flashlightState = {
    "on": False,
    "battery": 100.0,
    "maxRange": 600.0,
    "coneAngle": 30.0,
    "drainRate": 0.05
}

enemyState = {
    "x": float(ROOM_STEP),  # Safe viewing distance
    "y": 50.0,
    "z": float(ROOM_STEP),  # Safe viewing distance
    "active": True,  # ALWAYS ACTIVE FROM START
    "state": "CHASING",
    # Movement tuning: scarier but fair.
    "speedChasing": 0.55,
    "speedSlow": 0.18,
    "speedFrozen": 0.0,
    "speed": 0.55,
    "baseSpeed": 0.22,
    "activationDistance": 300.0,
    "collisionDistance": 40.0,
    "radius": 30.0,
    "mode": "LIGHT_REACTIVE",
    "patrolTargetX": 500.0,
    "patrolTargetZ": 500.0,
    "lastKnownPlayerX": 0.0,
    "lastKnownPlayerZ": 0.0,
    "transitionTimer": 0.0,

    # Stealth-horror AI (Option A): vision + hearing + simple FSM
    "aiState": "PATROL",  # PATROL | INVESTIGATE | CHASE | SEARCH
    "aiTimer": 0.0,
    "investigateX": 0.0,
    "investigateZ": 0.0,
    "searchTimer": 0.0,
    "searchTargetX": 0.0,
    "searchTargetZ": 0.0,
    "visionRange": 380.0,
    "visionFovDeg": 78.0,
    "hearingRange": 480.0,
    "facingX": 1.0,
    "facingZ": 0.0,

    # Fairness helpers
    "lostSightTimer": 0.0,
    "lostSightGrace": 1.2,

    # Difficulty-tuned chase scaling (used in updateEnemy)
    "chaseCloseDist": 130.0,
    "chaseFarDist": 280.0,
    "chaseCloseMult": 0.85,
    "chaseFarMult": 1.12,

    # Difficulty-tuned search persistence
    "searchDurationOnLost": 7.5,

    # Firing system
    "canFire": True,
    "fireRange": 300.0,
    "fireCooldown": 3.0,
    "lastFireTime": -999.0,
    "projectileSpeed": 4.5
}

# Enemy projectiles (visible red spheres)
projectiles = []

triggerZone = {
    "minX": 150.0,
    "maxX": 250.0,
    "minZ": -50.0,
    "maxZ": 50.0
}

keys = [
    {
        "x": 50.0,
        "y": 50.0,
        "z": 80.0,
        "colorR": 1.0,
        "colorG": 0.0,
        "colorB": 0.0,
        "collected": False,
        "visibleInNormal": True,
        "visibleInShadow": False
    },
    {
        "x": 250.0,
        "y": 50.0,
        "z": 150.0,
        "colorR": 0.0,
        "colorG": 0.0,
        "colorB": 1.0,
        "collected": False,
        "visibleInNormal": False,
        "visibleInShadow": True
    },
    {
        "x": 120.0,
        "y": 50.0,
        "z": 300.0,
        "colorR": 0.0,
        "colorG": 1.0,
        "colorB": 0.0,
        "collected": False,
        "visibleInNormal": True,
        "visibleInShadow": True
    }
]

keyRotation = 0.0
collectedKeyCount = 0

doors = [
    {
        "x": float(roomInfo["wallSize"]),
        "y": 0.0,
        "z": 0.0,
        "width": 140.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallThickness"]),
        "axis": "X",
        "state": "LOCKED",
        "requiredKey": "RED",
        "yOffset": 0.0,
        "opening": False,
        "fullyOpen": False
    },
    {
        "x": float(roomInfo["wallSize"]),
        "y": 0.0,
        "z": float(ROOM_STEP),
        "width": 140.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallThickness"]),
        "axis": "X",
        "state": "LOCKED",
        "requiredKey": "BLUE",
        "yOffset": 0.0,
        "opening": False,
        "fullyOpen": False
    },
    {
        "x": 0.0,
        "y": 0.0,
        "z": float(roomInfo["wallSize"]),
        "width": 140.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallThickness"]),
        "axis": "Z",
        "state": "LOCKED",
        "requiredKey": "GREEN",
        "yOffset": 0.0,
        "opening": False,
        "fullyOpen": False
    },

    # Extra doors (more routes). These are UNLOCKED so no new keys are required.
    {
        "x": float(ROOM_STEP),
        "y": 0.0,
        "z": float(roomInfo["wallSize"]),
        "width": 140.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallThickness"]),
        "axis": "Z",
        "state": "UNLOCKED",
        "requiredKey": "NONE",
        "yOffset": 0.0,
        "opening": False,
        "fullyOpen": False
    }
]

nearestDoor = None

codeLock = {
    "correctCode": 573,
    "enteredCode": [-1, -1, -1],
    "inputIndex": 0,
    "doorX": -float(roomInfo["wallSize"]),
    "doorY": 0.0,
    "doorZ": 0.0,
    "doorWidth": 140.0,
    "doorHeight": 200.0,
    "doorThickness": float(roomInfo["wallThickness"]),
    "doorAxis": "X",
    "doorYOffset": 0.0,
    "doorOpening": False,
    "doorFullyOpen": False,
    "unlocked": False,
    "message": "",
    "messageTimer": 0.0,
    "blinkTimer": 0.0,
    "showBlink": True
}

notes = [
    {
        "x": 70.0,
        "y": 50.0,
        "z": 120.0,
        "hint": "First digit: 5",
        "read": False
    },
    {
        "x": 220.0,
        "y": 50.0,
        "z": 180.0,
        "hint": "Second digit: 7",
        "read": False
    },
    {
        "x": 150.0,
        "y": 50.0,
        "z": 280.0,
        "hint": "Third digit: 3",
        "read": False
    }
]

nearestNote = None
nearCodeLock = False

NORMAL_REALITY = 0
SHADOW_REALITY = 1

realityState = {
    "current": NORMAL_REALITY,
    "transitioning": False,
    "transitionProgress": 0.0,
    "flashAlpha": 0.0,
    "oldClearColor": [0.05, 0.05, 0.05],
    "newClearColor": [0.05, 0.05, 0.05],
    "normalColor": [0.05, 0.05, 0.05],
    "shadowColor": [0.05, 0.0, 0.15]
}

phaseWalls = [
    {
        "x": float(roomInfo["wallSize"]) * 0.35,
        "y": 0.0,
        "z": float(roomInfo["wallSize"]) * 0.55,
        "width": 10.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallSize"]) * 0.50,
        "solidInNormal": True,
        "solidInShadow": False
    },
    {
        "x": float(roomInfo["wallSize"]) * 0.70,
        "y": 0.0,
        "z": float(roomInfo["wallSize"]) * 0.55,
        "width": 10.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallSize"]) * 0.50,
        "solidInNormal": False,
        "solidInShadow": True
    },

    # Extra walls/obstacles (always solid) to make rooms feel bigger and more maze-like.
    # Room 1
    {
        "x": -float(roomInfo["wallSize"]) * 0.25,
        "y": 0.0,
        "z": float(roomInfo["wallSize"]) * 0.10,
        "width": 12.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallSize"]) * 0.75,
        "solidInNormal": True,
        "solidInShadow": True
    },
    {
        "x": float(roomInfo["wallSize"]) * 0.10,
        "y": 0.0,
        "z": -float(roomInfo["wallSize"]) * 0.30,
        "width": float(roomInfo["wallSize"]) * 0.70,
        "height": 200.0,
        "thickness": 12.0,
        "solidInNormal": True,
        "solidInShadow": True
    },

    # Room 2
    {
        "x": float(ROOM_STEP) + float(roomInfo["wallSize"]) * 0.10,
        "y": 0.0,
        "z": float(roomInfo["wallSize"]) * 0.15,
        "width": 12.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallSize"]) * 0.80,
        "solidInNormal": True,
        "solidInShadow": True
    },
    {
        "x": float(ROOM_STEP) - float(roomInfo["wallSize"]) * 0.20,
        "y": 0.0,
        "z": -float(roomInfo["wallSize"]) * 0.15,
        "width": float(roomInfo["wallSize"]) * 0.60,
        "height": 200.0,
        "thickness": 12.0,
        "solidInNormal": True,
        "solidInShadow": True
    },

    # Room 3
    {
        "x": -float(roomInfo["wallSize"]) * 0.15,
        "y": 0.0,
        "z": float(ROOM_STEP) + float(roomInfo["wallSize"]) * 0.05,
        "width": 12.0,
        "height": 200.0,
        "thickness": float(roomInfo["wallSize"]) * 0.85,
        "solidInNormal": True,
        "solidInShadow": True
    },
    {
        "x": float(roomInfo["wallSize"]) * 0.20,
        "y": 0.0,
        "z": float(ROOM_STEP) - float(roomInfo["wallSize"]) * 0.25,
        "width": float(roomInfo["wallSize"]) * 0.75,
        "height": 200.0,
        "thickness": 12.0,
        "solidInNormal": True,
        "solidInShadow": True
    }
]

MENU = 0
PLAYING = 1
GAME_OVER = 2
ESCAPED = 3

gameState = {
    "state": MENU,
    "over": False,
    "message": "",
    "currentObjective": "Explore and find keys",
    "startTime": 0.0,
    "currentTime": 0.0,
    "fadeAlpha": 0.0,
    "fadingOut": False,
    "fadingIn": False,
    "nextState": MENU,
    "graceTime": 15.0,  # 15 second grace period - plenty of time to see the zombie!
    "timeSinceStart": 0.0
}

particles = []
footstepTimer = 0
enemyProximityPulse = 0.0

# Difficulty (F1/F2/F3): affects enemy sensing + speed.
difficultyState = {
    "mode": "NORMAL"  # EASY | NORMAL | HARD
}

def applyDifficulty(mode):
    mode = str(mode).upper().strip()
    if mode not in ("EASY", "NORMAL", "HARD"):
        mode = "NORMAL"
    difficultyState["mode"] = mode

    # Defaults (NORMAL)
    if mode == "EASY":
        enemyState["speedChasing"] = 0.40
        enemyState["baseSpeed"] = 0.17
        enemyState["visionRange"] = 315.0
        enemyState["visionFovDeg"] = 70.0
        enemyState["hearingRange"] = 360.0
        enemyState["lostSightGrace"] = 1.8
        enemyState["hearingInvestigateThreshold"] = 0.78
        enemyState["hearingVeryLoudThreshold"] = 1.10
        enemyState["chaseCloseMult"] = 0.75
        enemyState["chaseFarMult"] = 1.06
        enemyState["searchDurationOnLost"] = 5.5
        gameState["graceTime"] = 20.0
        enemyState["fireRange"] = 280.0
        enemyState["fireCooldown"] = 4.0
        enemyState["projectileSpeed"] = 3.5
    elif mode == "HARD":
        enemyState["speedChasing"] = 0.85  # Much faster chase (was 0.70)
        enemyState["baseSpeed"] = 0.35  # Faster patrol (was 0.28)
        enemyState["visionRange"] = 550.0  # Extended vision (was 450)
        enemyState["visionFovDeg"] = 95.0  # Wider FOV (was 88)
        enemyState["hearingRange"] = 750.0  # Hears much further (was 620)
        enemyState["lostSightGrace"] = 0.6  # Gives up slower (was 0.9)
        enemyState["hearingInvestigateThreshold"] = 0.30  # Hears quieter sounds (was 0.45)
        enemyState["hearingVeryLoudThreshold"] = 0.60  # Lower loud threshold (was 0.75)
        enemyState["chaseCloseMult"] = 0.98  # Almost full speed close (was 0.92)
        enemyState["chaseFarMult"] = 1.25  # Even faster far chase (was 1.15)
        enemyState["searchDurationOnLost"] = 12.0  # Searches much longer (was 8.5)
        gameState["graceTime"] = 8.0  # Very short grace period (was 12.0)
        enemyState["fireRange"] = 350.0  # Long range firing
        enemyState["fireCooldown"] = 2.0  # Fast firing
        enemyState["projectileSpeed"] = 6.0  # Fast projectiles
    else:  # NORMAL
        enemyState["speedChasing"] = 0.55  # Faster chase (was 0.45)
        enemyState["baseSpeed"] = 0.24  # Faster patrol (was 0.19)
        enemyState["visionRange"] = 380.0  # Better vision (was 335)
        enemyState["visionFovDeg"] = 78.0  # Wider FOV (was 72)
        enemyState["hearingRange"] = 480.0  # Better hearing (was 400)
        enemyState["lostSightGrace"] = 1.2  # Shorter grace (was 1.55)
        enemyState["hearingInvestigateThreshold"] = 0.60  # More sensitive (was 0.72)
        enemyState["hearingVeryLoudThreshold"] = 0.90  # Lower threshold (was 1.02)
        enemyState["chaseCloseMult"] = 0.88  # Faster close chase (was 0.80)
        enemyState["chaseFarMult"] = 1.14  # Faster far chase (was 1.08)
        enemyState["searchDurationOnLost"] = 8.5  # Longer search (was 6.5)
        gameState["graceTime"] = 14.0  # Shorter grace (was 17.0)
        enemyState["fireRange"] = 300.0  # Medium range firing
        enemyState["fireCooldown"] = 3.0  # Medium firing speed
        enemyState["projectileSpeed"] = 4.5  # Medium projectile speed

    # Keep runtime timer aligned when switching mid-run.
    enemyState["lostSightTimer"] = min(enemyState.get("lostSightTimer", 0.0), enemyState.get("lostSightGrace", 1.2))

# Stealth-horror sensing: short-lived noise events (footsteps/doors)
noiseEvents = []

def emitNoise(x, z, strength, ttl=1.5):
    try:
        noiseEvents.append({
            "x": float(x),
            "z": float(z),
            "strength": float(strength),
            "ttl": float(ttl)
        })
    except Exception:
        return

def updateNoiseEvents(dt):
    if not noiseEvents:
        return
    for ev in noiseEvents:
        ev["ttl"] -= dt
    noiseEvents[:] = [ev for ev in noiseEvents if ev["ttl"] > 0.0]

def hasLineOfSight2D(ax, az, bx, bz):
    walls = getWallAABBs()
    for wall in walls:
        if checkRayWallIntersection(ax, az, bx, bz, wall):
            return False
    return True

def getBestHeardNoise(ex, ez, hearingRange):
    best = None
    bestScore = 0.0
    for ev in noiseEvents:
        dist = calculateDistance2D(ex, ez, ev["x"], ev["z"])
        if dist > hearingRange:
            continue

        # Fairness: sounds through walls are strongly dampened.
        hasLos = hasLineOfSight2D(ex, ez, ev["x"], ev["z"])
        occlusionFactor = 1.0 if hasLos else 0.25
        score = (ev["strength"] * occlusionFactor) / (dist + 1.0)
        if score > bestScore:
            bestScore = score
            best = ev
    return best, bestScore

def canEnemySeePlayer():
    ex = enemyState["x"]
    ez = enemyState["z"]
    px = playerState["x"]
    pz = playerState["z"]

    dx = px - ex
    dz = pz - ez
    dist = math.sqrt(dx*dx + dz*dz)
    if dist < 0.001:
        return True

    visionRange = enemyState.get("visionRange", 420.0)
    fovDeg = enemyState.get("visionFovDeg", 80.0)

    # Darkness stealth: in darker areas, enemy has shorter effective vision.
    try:
        brightnessAtPlayer = getTotalBrightness(px, playerState.get("y", 50.0), pz)
    except Exception:
        brightnessAtPlayer = 0.5
    brightnessAtPlayer = max(0.0, min(1.0, brightnessAtPlayer))
    # Map brightness [0..1] -> multiplier [0.70..1.00]
    darknessMul = 0.70 + 0.30 * brightnessAtPlayer
    visionRange *= darknessMul

    # Flashlight makes you easier to spot; shadow reality reduces vision.
    if flashlightState.get("on", False):
        visionRange *= 1.12
        fovDeg *= 1.06
    if realityState.get("current") == SHADOW_REALITY:
        visionRange *= 0.8

    if dist > visionRange:
        return False

    fx = enemyState.get("facingX", 1.0)
    fz = enemyState.get("facingZ", 0.0)
    flen = math.sqrt(fx*fx + fz*fz)
    if flen < 0.001:
        fx, fz = 1.0, 0.0
    else:
        fx /= flen
        fz /= flen

    dxn = dx / dist
    dzn = dz / dist
    dot = fx*dxn + fz*dzn
    threshold = math.cos(math.radians(fovDeg * 0.5))
    if dot < threshold:
        return False

    return hasLineOfSight2D(ex, ez, px, pz)

cheatState = {
    "active": False,
    "noclip": False,
    "godMode": False,
    "slowMotion": False,
    "enemyFrozen": False,
    "debugOverlay": False,
    "timeScale": 1.0,
    "movementSpeedMultiplier": 3.0
}

autoPilotState = {
    "active": False,
    "step": 0,
    "targetX": 0.0,
    "targetZ": 0.0,
    "message": "",
    "waitTimer": 0,
    "steps": [
        {"action": "collect_key", "keyIndex": 0, "message": "Collecting RED KEY..."},
        {"action": "collect_key", "keyIndex": 1, "message": "Collecting BLUE KEY..."},
        {"action": "collect_key", "keyIndex": 2, "message": "Collecting GREEN KEY..."},
        {"action": "goto", "x": 70.0, "z": 120.0, "message": "Reading Note 1..."},
        {"action": "goto", "x": 220.0, "z": 180.0, "message": "Reading Note 2..."},
        {"action": "goto", "x": 150.0, "z": 280.0, "message": "Reading Note 3..."},
        {"action": "goto", "x": -float(roomInfo["wallSize"]), "z": 0.0, "message": "Entering code 573..."},
        {"action": "enter_code", "message": "Code entered! Door unlocking..."},
        {"action": "goto", "x": -float(roomInfo["wallSize"]) - 80.0, "z": 0.0, "message": "Moving to exit..."},
        {"action": "complete", "message": "ESCAPING!"}
    ]
}

keysPressed = {}
cheatSequence = []


def _normalizeKey(key):
    # Normalize ASCII letter keys so we track one state (e.g., b'W' == b'w').
    try:
        if isinstance(key, (bytes, bytearray)) and len(key) == 1:
            c = key[0]
            if 65 <= c <= 90:
                return bytes([c + 32])
    except Exception:
        return key
    return key

# Frame timing (real dt).
frameDt = 0.016
frameDtScale = 1.0
_lastFrameMs = None


def _updateFrameTiming():
    """Update global frameDt and frameDtScale using GLUT elapsed time."""
    global frameDt, frameDtScale, _lastFrameMs

    nowMs = glutGet(GLUT_ELAPSED_TIME)
    if _lastFrameMs is None:
        _lastFrameMs = nowMs
        frameDt = 0.016
        frameDtScale = 1.0
        return

    dt = (nowMs - _lastFrameMs) / 1000.0
    _lastFrameMs = nowMs

    # Clamp: avoids giant jumps when the window is dragged or loses focus.
    if dt < 0.0:
        dt = 0.0
    if dt > 0.05:
        dt = 0.05

    frameDt = dt
    base = 0.016
    frameDtScale = (dt / base) if base > 0.0 else 1.0


def _updateHeldMovement(dt):
    """Apply smooth movement based on key-hold state."""
    if gameState.get("state") != PLAYING or gameState.get("over"):
        return

    # Treat playerState['speed'] as "units per frame at 60 FPS" for backwards compatibility.
    moveSpeedPerSec = float(playerState.get("speed", 5.0)) * 60.0
    turnRateDegPerSec = 140.0

    w = keysPressed.get(b'w', False)
    s = keysPressed.get(b's', False)
    a = keysPressed.get(b'a', False)
    d = keysPressed.get(b'd', False)

    # Rotation (A/D)
    if a and not d:
        playerState["yaw"] = (playerState["yaw"] - turnRateDegPerSec * dt) % 360.0
    elif d and not a:
        playerState["yaw"] = (playerState["yaw"] + turnRateDegPerSec * dt) % 360.0

    # Translation (W/S)
    if (w and not s) or (s and not w):
        sign = 1.0 if w else -1.0
        yawRad = math.radians(playerState["yaw"])
        dist = moveSpeedPerSec * dt * sign
        dx = dist * math.cos(yawRad)
        dz = dist * math.sin(yawRad)
        tryMove(dx, dz)

teleportWaypoints = [
    {"x": 0.0, "y": 50.0, "z": 0.0, "name": "Room 1"},
    {"x": float(ROOM_STEP), "y": 50.0, "z": 0.0, "name": "Room 2"},
    {"x": 0.0, "y": 50.0, "z": float(ROOM_STEP), "name": "Room 3"},
    {"x": float(ROOM_STEP), "y": 50.0, "z": float(ROOM_STEP), "name": "Room 4"},
    {"x": -float(ROOM_STEP), "y": 50.0, "z": 0.0, "name": "Room 5"}
]

def init():
    try:
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glClearColor(0.05, 0.05, 0.05, 1.0)
        _applyFogSettings()
        # Ensure difficulty tuning is applied at boot.
        applyDifficulty(difficultyState.get("mode", "NORMAL"))
        print("OpenGL initialized successfully")
    except Exception as e:
        print(f"OpenGL initialization failed: {e}")
        exit(1)

def applyRealityTint(baseR, baseG, baseB):
    if realityState["current"] == SHADOW_REALITY:
        r = min(baseR * 0.7, 1.0)
        g = min(baseG * 0.5, 1.0)
        b = min(baseB * 1.2, 1.0)
        return (r, g, b)
    return (baseR, baseG, baseB)

def lerp(a, b, t):
    return a + (b - a) * t

def toggleReality():
    if realityState["transitioning"]:
        return
    
    realityState["oldClearColor"] = list(realityState["newClearColor"])
    
    if realityState["current"] == NORMAL_REALITY:
        realityState["current"] = SHADOW_REALITY
        realityState["newClearColor"] = list(realityState["shadowColor"])
        
        if enemyState["active"]:
            enemyState["transitionTimer"] = 60.0
            enemyState["lastKnownPlayerX"] = playerState["x"]
            enemyState["lastKnownPlayerZ"] = playerState["z"]
            generatePatrolWaypoint()
        
        print("Shifted to SHADOW REALITY")
    else:
        realityState["current"] = NORMAL_REALITY
        realityState["newClearColor"] = list(realityState["normalColor"])
        
        if enemyState["active"]:
            enemyState["transitionTimer"] = 0.0
        
        print("Shifted to NORMAL REALITY")
    
    realityState["transitioning"] = True
    realityState["transitionProgress"] = 0.0
    realityState["flashAlpha"] = 1.0

def updateRealityTransition():
    if realityState["transitioning"]:
        realityState["transitionProgress"] += 0.05 * frameDtScale
        realityState["flashAlpha"] -= 0.05 * frameDtScale
        
        if realityState["flashAlpha"] < 0.0:
            realityState["flashAlpha"] = 0.0
        
        if realityState["transitionProgress"] >= 1.0:
            realityState["transitionProgress"] = 1.0
            realityState["transitioning"] = False
        
        currentR = lerp(realityState["oldClearColor"][0], realityState["newClearColor"][0], realityState["transitionProgress"])
        currentG = lerp(realityState["oldClearColor"][1], realityState["newClearColor"][1], realityState["transitionProgress"])
        currentB = lerp(realityState["oldClearColor"][2], realityState["newClearColor"][2], realityState["transitionProgress"])
        glClearColor(currentR, currentG, currentB, 1.0)
        _applyFogSettings()

def spawnFootstepParticle():
    particle = {
        "x": playerState["x"],
        "y": 5.0,
        "z": playerState["z"],
        "size": 5.0,
        "lifetime": 30.0,
        "maxLifetime": 30.0
    }
    particles.append(particle)

def updateParticles():
    global particles
    
    for particle in particles[:]:
        particle["lifetime"] -= 1.0 * frameDtScale
        particle["y"] += 0.5 * frameDtScale
        particle["size"] -= 0.1 * frameDtScale
        
        if particle["lifetime"] <= 0 or particle["size"] <= 0:
            particles.remove(particle)

def drawParticles():
    for particle in particles:
        brightness = getTotalBrightness(particle["x"], particle["y"], particle["z"])
        alpha = particle["lifetime"] / particle["maxLifetime"]
        
        glColor4f(0.5 * brightness, 0.5 * brightness, 0.5 * brightness, alpha)
        
        glPushMatrix()
        glTranslatef(particle["x"], particle["y"], particle["z"])
        quadric = gluNewQuadric()
        gluSphere(quadric, particle["size"], 8, 8)
        gluDeleteQuadric(quadric)
        glPopMatrix()

def drawEnemyProximityWarning():
    if not enemyState["active"]:
        return
    
    px = playerState["x"]
    pz = playerState["z"]
    ex = enemyState["x"]
    ez = enemyState["z"]
    
    distance = math.sqrt((px - ex) ** 2 + (pz - ez) ** 2)

    ai = enemyState.get("aiState", "PATROL")
    isChasing = ai == "CHASE"
    isSearching = ai == "SEARCH"
    hasLos = canEnemySeePlayer()

    # Threat model: give earlier warning when chased / in LOS.
    dangerRange = 320.0 if isChasing else 240.0
    base = 1.0 - (distance / max(1.0, dangerRange))
    base = 0.0 if base < 0.0 else (1.0 if base > 1.0 else base)

    chaseBoost = 1.0 if isChasing else (0.65 if isSearching else 0.45)
    losBoost = 1.0 if hasLos else (0.75 if enemyState.get("lostSightTimer", 0.0) > 0.0 else 0.5)
    threat = base * chaseBoost * losBoost
    
    # Still show a light warning when actively chased but slightly out of range.
    if isChasing and threat <= 0.0 and distance < dangerRange * 1.2:
        threat = 0.08

    if threat <= 0.01:
        return

    pulseSpeed = 4.0 + (6.0 if isChasing else 2.0)
    pulse = (math.sin(enemyProximityPulse * pulseSpeed) * 0.5 + 0.5)
    alpha = threat * (0.18 + 0.22 * pulse)
    thickness = 8.0 + 18.0 * threat
    if thickness > 28.0:
        thickness = 28.0

    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)

    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    # Vignette-like border
    glColor4f(1.0, 0.0, 0.0, alpha)

    t = thickness
    glBegin(GL_QUADS)
    glVertex2f(0, 800 - t)
    glVertex2f(1000, 800 - t)
    glVertex2f(1000, 800)
    glVertex2f(0, 800)
    glEnd()

    glBegin(GL_QUADS)
    glVertex2f(0, 0)
    glVertex2f(1000, 0)
    glVertex2f(1000, t)
    glVertex2f(0, t)
    glEnd()

    glBegin(GL_QUADS)
    glVertex2f(0, 0)
    glVertex2f(t, 0)
    glVertex2f(t, 800)
    glVertex2f(0, 800)
    glEnd()

    glBegin(GL_QUADS)
    glVertex2f(1000 - t, 0)
    glVertex2f(1000, 0)
    glVertex2f(1000, 800)
    glVertex2f(1000 - t, 800)
    glEnd()

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

    # Text warning (kept minimal + only when it matters)
    if isChasing and alpha > 0.10:
        drawTextCentered(740, "DANGER: RUN!", color=(1.0, 0.25, 0.25))

def updateObjective():
    if collectedKeyCount < 3:
        if not keys[0]["collected"]:
            gameState["currentObjective"] = "Find RED KEY"
        elif not keys[1]["collected"]:
            gameState["currentObjective"] = "Find BLUE KEY"
        elif not keys[2]["collected"]:
            gameState["currentObjective"] = "Find GREEN KEY"
    elif not codeLock["unlocked"]:
        gameState["currentObjective"] = "Enter the Code"
    else:
        gameState["currentObjective"] = "ESCAPE!"

def updateGameState():
    if codeLock["doorFullyOpen"]:
        px = playerState["x"]
        pz = playerState["z"]
        
        dx = codeLock["doorX"]
        dz = codeLock["doorZ"]
        
        distance = math.sqrt((px-dx)**2 + (pz-dz)**2)
        
        if distance < 50.0:
            gameState["state"] = ESCAPED
            print("Victory! You escaped!")

def updateFadeTransition():
    if gameState["fadingOut"]:
        gameState["fadeAlpha"] += 0.05 * frameDtScale
        if gameState["fadeAlpha"] >= 1.0:
            gameState["fadeAlpha"] = 1.0
            gameState["fadingOut"] = False
            gameState["state"] = gameState["nextState"]
            gameState["fadingIn"] = True
    elif gameState["fadingIn"]:
        gameState["fadeAlpha"] -= 0.05 * frameDtScale
        if gameState["fadeAlpha"] <= 0.0:
            gameState["fadeAlpha"] = 0.0
            gameState["fadingIn"] = False

def checkCheatActivation(key):
    if key == b'c' or key == b'C':
        print(f"[CHEAT] C key pressed! Current state: active={cheatState['active']}")
        # Toggle cheat mode on/off
        if cheatState["active"]:
            # Deactivate cheat mode
            print("CHEAT MODE DEACTIVATED")
            cheatState["active"] = False
            cheatState["godMode"] = False
            cheatState["enemyFrozen"] = False
            cheatState["noclip"] = False
            cheatState["slowMotion"] = False
            cheatState["debugOverlay"] = False
            cheatState["timeScale"] = 1.0
        else:
            # Activate cheat mode
            print("CHEAT MODE ACTIVATED: God Mode + Enemy Frozen + Noclip")
            cheatState["active"] = True
            cheatState["godMode"] = True
            cheatState["enemyFrozen"] = True
            cheatState["noclip"] = True
        
        print(f"[CHEAT] After toggle: active={cheatState['active']}, godMode={cheatState['godMode']}, enemyFrozen={cheatState['enemyFrozen']}, noclip={cheatState['noclip']}")
        
        # Visual feedback
        realityState["flashAlpha"] = 0.3
        
        return True
    return False

def startNextAutoPilotStep():
    if autoPilotState["step"] >= len(autoPilotState["steps"]):
        autoPilotState["active"] = False
        return
    
    currentStep = autoPilotState["steps"][autoPilotState["step"]]
    autoPilotState["message"] = currentStep["message"]
    print(currentStep["message"])
    
    if currentStep["action"] == "collect_key":
        keyIndex = currentStep["keyIndex"]
        key = keys[keyIndex]
        autoPilotState["targetX"] = key["x"]
        autoPilotState["targetZ"] = key["z"]
        
        # Switch reality if needed
        if keyIndex == 1 and realityState["current"] == NORMAL_REALITY:
            toggleReality()
        elif keyIndex == 2 and realityState["current"] == SHADOW_REALITY:
            toggleReality()
    
    elif currentStep["action"] == "goto":
        autoPilotState["targetX"] = currentStep["x"]
        autoPilotState["targetZ"] = currentStep["z"]
    
    elif currentStep["action"] == "enter_digit":
        # Enter a single digit
        digit = currentStep["digit"]
        digitIndex = currentStep["digitIndex"]
        codeLock["enteredCode"][digitIndex] = digit
        codeLock["inputIndex"] = digitIndex + 1
        autoPilotState["waitTimer"] = 120  # Wait 2 seconds between digits
        print(f"Entering digit {digit}...")
    
    elif currentStep["action"] == "verify_code":
        # Verify the complete code
        verifyCode()
        autoPilotState["waitTimer"] = 240  # Wait 4 seconds to see door unlock
    
    elif currentStep["action"] == "enter_code":
        # Enter the code
        codeLock["enteredCode"][0] = 5
        codeLock["enteredCode"][1] = 7
        codeLock["enteredCode"][2] = 3
        codeLock["inputIndex"] = 3
        verifyCode()
        autoPilotState["waitTimer"] = 240  # Wait 4 seconds to see code entry
    
    elif currentStep["action"] == "complete":
        autoPilotState["waitTimer"] = 180  # Wait 3 seconds before completion

def updateAutoPilot():
    if not autoPilotState["active"]:
        return
    
    # Wait timer for pauses
    if autoPilotState["waitTimer"] > 0:
        autoPilotState["waitTimer"] -= 1
        if autoPilotState["waitTimer"] == 0:
            autoPilotState["step"] += 1
            startNextAutoPilotStep()
        return
    
    currentStep = autoPilotState["steps"][autoPilotState["step"]]
    
    if currentStep["action"] == "enter_code" or currentStep["action"] == "complete":
        return
    
    # Move towards target
    px = playerState["x"]
    pz = playerState["z"]
    tx = autoPilotState["targetX"]
    tz = autoPilotState["targetZ"]
    
    dx = tx - px
    dz = tz - pz
    distance = math.sqrt(dx*dx + dz*dz)
    
    # Face the target
    if abs(dx) > 0.1 or abs(dz) > 0.1:
        targetYaw = math.degrees(math.atan2(dz, dx))
        playerState["yaw"] = targetYaw
    
    # Move towards target - ULTRA SLOW SPEED
    if distance > 10.0:
        moveSpeed = 0.08  # Ultra slow movement for maximum visibility
        normalizedDx = dx / distance * moveSpeed
        normalizedDz = dz / distance * moveSpeed
        tryMove(normalizedDx, normalizedDz)
    else:
        # Reached target
        if currentStep["action"] == "collect_key":
            keyIndex = currentStep["keyIndex"]
            # Only collect if not already collected (avoid duplicate from proximity check)
            if not keys[keyIndex]["collected"]:
                keys[keyIndex]["collected"] = True
                global collectedKeyCount
                collectedKeyCount += 1
                print(f"Key {keyIndex + 1} collected! ({collectedKeyCount}/3)")
        
        elif currentStep["action"] == "goto":
            # Read note if near one
            for note in notes:
                if not note["read"]:
                    ndx = note["x"] - px
                    ndz = note["z"] - pz
                    ndist = math.sqrt(ndx*ndx + ndz*ndz)
                    if ndist < 50.0:
                        note["read"] = True
                        print(f"Note read: {note['hint']}")
        
        # Move to next step - EXTRA LONG PAUSE (8 seconds)
        autoPilotState["step"] += 1
        autoPilotState["waitTimer"] = 480  # 8 second pause between steps for maximum viewing time
        startNextAutoPilotStep()

def collectAllKeys():
    """Start autopilot to visually collect all uncollected keys"""
    # Build a custom autopilot sequence for uncollected keys only
    keySteps = []
    keyNames = ["RED", "BLUE", "GREEN"]  # Based on the 3 keys in order
    
    for i, key in enumerate(keys):
        if not key.get("collected", False):
            keyName = keyNames[i] if i < len(keyNames) else f"KEY {i+1}"
            keySteps.append({
                "action": "collect_key",
                "keyIndex": i,
                "message": f"Collecting {keyName} KEY..."
            })
    
    if not keySteps:
        print("ALL KEYS ALREADY COLLECTED")
        return
    
    # Start autopilot with key collection steps
    autoPilotState["active"] = True
    autoPilotState["step"] = 0
    autoPilotState["waitTimer"] = 0
    autoPilotState["steps"] = keySteps
    startNextAutoPilotStep()
    print("AUTO-COLLECTING KEYS (CHEAT) - Watch the screen!")

def autoSolveCodeLock():
    """Start complete autopilot: collect all keys, read notes, solve code digit by digit, and escape"""
    if codeLock["unlocked"]:
        print("CODE ALREADY UNLOCKED")
        return
    
    # Build complete sequence: collect keys -> read notes -> code lock -> enter digits -> escape
    steps = []
    keyNames = ["RED", "BLUE", "GREEN"]
    
    # Step 1: Collect any uncollected keys
    for i, key in enumerate(keys):
        if not key.get("collected", False):
            keyName = keyNames[i] if i < len(keyNames) else f"KEY {i+1}"
            steps.append({
                "action": "collect_key",
                "keyIndex": i,
                "message": f"Collecting {keyName} KEY..."
            })
    
    # Step 2: Visit all notes to read the code
    for i, note in enumerate(notes):
        steps.append({
            "action": "goto",
            "x": note["x"],
            "z": note["z"],
            "message": f"Reading Note {i+1}: {note['hint']}..."
        })
    
    # Step 3: Move to code lock
    codeLockX = codeLock["doorX"]
    codeLockZ = codeLock["doorZ"]
    approachX = codeLockX + 80.0
    approachZ = codeLockZ
    
    steps.append({"action": "goto", "x": approachX, "z": approachZ, "message": "Approaching code lock panel..."})
    
    # Step 4: Enter each digit one by one
    codeDigits = [5, 7, 3]
    for i, digit in enumerate(codeDigits):
        steps.append({"action": "enter_digit", "digit": digit, "digitIndex": i, "message": f"Typing digit: {digit}"})
    
    # Step 5: Verify the code
    steps.append({"action": "verify_code", "message": "Verifying code..."})
    
    # Step 6: Move through the final door to escape
    steps.append({"action": "goto", "x": codeLockX - 80.0, "z": codeLockZ, "message": "Moving through unlocked door..."})
    
    # Step 7: Complete escape
    steps.append({"action": "complete", "message": "ESCAPING!"})
    
    # Start autopilot
    autoPilotState["active"] = True
    autoPilotState["step"] = 0
    autoPilotState["waitTimer"] = 0
    autoPilotState["steps"] = steps
    startNextAutoPilotStep()
    print("AUTO-PILOT ACTIVATED (CHEAT) - Full realistic escape sequence starting!")

def teleportToWaypoint(index):
    if 0 <= index < len(teleportWaypoints):
        waypoint = teleportWaypoints[index]
        playerState["x"] = waypoint["x"]
        playerState["y"] = waypoint["y"]
        playerState["z"] = waypoint["z"]
        realityState["flashAlpha"] = 1.0
        print(f"Teleported to {waypoint['name']}")

def getBrightness(objX, objY, objZ):
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]
    
    dx = objX - px
    dy = objY - py
    dz = objZ - pz
    distance = math.sqrt(dx*dx + dy*dy + dz*dz)
    
    maxDistance = 400.0
    brightness = 1.0 - (distance / maxDistance)
    
    if brightness < 0.35:
        brightness = 0.35
    if brightness > 1.0:
        brightness = 1.0
    
    if flashlightState["battery"] <= 0:
        brightness += 0.25
        if brightness > 1.0:
            brightness = 1.0
    
    return brightness

def isInFlashlightCone(objX, objY, objZ):
    if not flashlightState["on"]:
        return False
    
    if flashlightState["battery"] <= 0:
        return False
    
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]
    yaw = playerState["yaw"]
    
    yawRad = math.radians(yaw)
    forwardX = math.cos(yawRad)
    forwardZ = math.sin(yawRad)
    
    toObjX = objX - px
    toObjY = objY - py
    toObjZ = objZ - pz
    
    distance = math.sqrt(toObjX*toObjX + toObjY*toObjY + toObjZ*toObjZ)
    
    if distance > flashlightState["maxRange"]:
        return False
    
    if distance < 0.001:
        return False
    
    toObjLenXZ = math.sqrt(toObjX*toObjX + toObjZ*toObjZ)
    if toObjLenXZ < 0.001:
        return False
    
    toObjX_norm = toObjX / toObjLenXZ
    toObjZ_norm = toObjZ / toObjLenXZ
    
    dot = forwardX * toObjX_norm + forwardZ * toObjZ_norm
    
    coneAngleRad = math.radians(flashlightState["coneAngle"])
    coneThreshold = math.cos(coneAngleRad)
    
    return dot > coneThreshold

def getTotalBrightness(objX, objY, objZ):
    brightness = getBrightness(objX, objY, objZ)
    
    if isInFlashlightCone(objX, objY, objZ):
        px = playerState["x"]
        py = playerState["y"]
        pz = playerState["z"]
        
        dx = objX - px
        dy = objY - py
        dz = objZ - pz
        distance = math.sqrt(dx*dx + dy*dy + dz*dz)
        
        flashlightIntensity = 1.0 - (distance / flashlightState["maxRange"])
        if flashlightIntensity < 0:
            flashlightIntensity = 0
        
        brightness += flashlightIntensity * 0.8
        
        if brightness > 1.0:
            brightness = 1.0
    
    return brightness

def getEnemyBehaviorState():
    if not flashlightState["on"]:
        return "CHASING"
    
    if isInFlashlightCone(enemyState["x"], enemyState["y"], enemyState["z"]):
        return "FROZEN"
    
    return "SLOW"

def checkTriggerZone():
    px = playerState["x"]
    pz = playerState["z"]
    
    if (px > triggerZone["minX"] and px < triggerZone["maxX"] and 
        pz > triggerZone["minZ"] and pz < triggerZone["maxZ"]):
        return True
    return False

def calculateDistance3D(x1, y1, z1, x2, y2, z2):
    dx = x2 - x1
    dy = y2 - y1
    dz = z2 - z1
    return math.sqrt(dx*dx + dy*dy + dz*dz)

def calculateDistance2D(x1, z1, x2, z2):
    dx = x2 - x1
    dz = z2 - z1
    return math.sqrt(dx*dx + dz*dz)

def checkRayWallIntersection(startX, startZ, endX, endZ, wall):
    rayDirX = endX - startX
    rayDirZ = endZ - startZ
    rayLength = math.sqrt(rayDirX*rayDirX + rayDirZ*rayDirZ)
    
    if rayLength < 0.001:
        return False
    
    rayDirX /= rayLength
    rayDirZ /= rayLength
    
    steps = int(rayLength / 5.0) + 1
    if steps < 2:
        steps = 2
    
    for i in range(steps + 1):
        t = i / float(steps)
        testX = startX + rayDirX * rayLength * t
        testZ = startZ + rayDirZ * rayLength * t
        
        if (testX > wall["minX"] and testX < wall["maxX"] and
            testZ > wall["minZ"] and testZ < wall["maxZ"]):
            return True
    
    return False

def tryEnemyMove(dirX, dirZ, speed):
    ex = enemyState["x"]
    ez = enemyState["z"]
    
    # Treat speed as "units per frame at 60 FPS" for backwards compatibility.
    actualSpeed = speed * frameDtScale * cheatState.get("timeScale", 1.0)
    nextX = ex + dirX * actualSpeed
    nextZ = ez + dirZ * actualSpeed
    
    walls = getWallAABBs()
    
    blocked = False
    for wall in walls:
        if checkRayWallIntersection(ex, ez, nextX, nextZ, wall):
            blocked = True
            break
    
    if not blocked:
        enemyState["x"] = nextX
        enemyState["z"] = nextZ
        enemyState["facingX"] = dirX
        enemyState["facingZ"] = dirZ
        return True
    else:
        trySpeed = speed * frameDtScale * cheatState.get("timeScale", 1.0)
        tryX = ex + dirX * trySpeed
        tryZ = ez
        
        blockedX = False
        for wall in walls:
            if checkRayWallIntersection(ex, ez, tryX, tryZ, wall):
                blockedX = True
                break
        
        if not blockedX:
            enemyState["x"] = tryX
            enemyState["facingX"] = dirX
            enemyState["facingZ"] = 0.0
            return True
        
        tryX = ex
        tryZ = ez + dirZ * trySpeed
        
        blockedZ = False
        for wall in walls:
            if checkRayWallIntersection(ex, ez, tryX, tryZ, wall):
                blockedZ = True
                break
        
        if not blockedZ:
            enemyState["z"] = tryZ
            enemyState["facingX"] = 0.0
            enemyState["facingZ"] = dirZ
            return True
    
    return False

def checkSphereCollision():
    # GRACE PERIOD PROTECTION: Don't check collision during grace period
    if gameState["timeSinceStart"] < gameState["graceTime"]:
        return False
    
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]
    
    ex = enemyState["x"]
    ey = enemyState["y"]
    ez = enemyState["z"]
    
    distance = calculateDistance3D(px, py, pz, ex, ey, ez)
    
    playerRadius = playerState["radius"]
    enemyRadius = enemyState["radius"]
    
    if distance < (playerRadius + enemyRadius):
        return True
    return False

def generatePatrolWaypoint():
    wallSize = roomInfo["wallSize"]
    margin = 70.0
    roomBounds = []
    for r in rooms:
        roomBounds.append({
            "minX": r["x"] - wallSize,
            "maxX": r["x"] + wallSize,
            "minZ": r["z"] - wallSize,
            "maxZ": r["z"] + wallSize
        })

    selectedRoom = random.choice(roomBounds)

    targetX = random.uniform(selectedRoom["minX"] + margin, selectedRoom["maxX"] - margin)
    targetZ = random.uniform(selectedRoom["minZ"] + margin, selectedRoom["maxZ"] - margin)
    
    enemyState["patrolTargetX"] = targetX
    enemyState["patrolTargetZ"] = targetZ

def updateEnemy():
    if gameState["over"]:
        return

    if cheatState["enemyFrozen"]:
        return

    # Grace period: no enemy movement/attacks.
    if gameState["timeSinceStart"] < gameState["graceTime"]:
        return

    if not enemyState["active"]:
        if checkTriggerZone():
            enemyState["active"] = True
            print("Enemy activated by trigger zone!")
        return

    # Timers should respect slow-motion cheat.
    dt = frameDt * cheatState.get("timeScale", 1.0)

    px = playerState["x"]
    pz = playerState["z"]
    ex = enemyState["x"]
    ez = enemyState["z"]

    # Senses
    sawPlayer = canEnemySeePlayer()
    hearingRange = enemyState.get("hearingRange", 520.0)
    if realityState.get("current") == SHADOW_REALITY:
        hearingRange *= 1.1
    heardNoise, heardScore = getBestHeardNoise(ex, ez, hearingRange)

    if sawPlayer:
        enemyState["aiState"] = "CHASE"
        enemyState["lastKnownPlayerX"] = px
        enemyState["lastKnownPlayerZ"] = pz
        enemyState["searchTimer"] = 0.0
        enemyState["lostSightTimer"] = enemyState.get("lostSightGrace", 1.2)
    else:
        # If we lose line-of-sight mid-chase, keep pressure for a short grace window
        # (prevents jittery / unfair instant drop).
        if enemyState["aiState"] == "CHASE":
            enemyState["lostSightTimer"] = max(0.0, enemyState.get("lostSightTimer", 0.0) - dt)
            if enemyState["lostSightTimer"] <= 0.0:
                enemyState["aiState"] = "SEARCH"
                enemyState["searchTimer"] = float(enemyState.get("searchDurationOnLost", 7.5))
                enemyState["searchTargetX"] = enemyState["lastKnownPlayerX"]
                enemyState["searchTargetZ"] = enemyState["lastKnownPlayerZ"]

        # Hearing threshold: higher = fairer, lower = scarier.
        # Let loud / close noises pull the enemy out of PATROL/SEARCH.
        investigateThreshold = float(enemyState.get("hearingInvestigateThreshold", 0.55))
        veryLoudThreshold = float(enemyState.get("hearingVeryLoudThreshold", 0.85))

        if enemyState["aiState"] in ("PATROL", "SEARCH") and heardNoise is not None and heardScore > investigateThreshold:
            enemyState["aiState"] = "INVESTIGATE"
            enemyState["investigateX"] = heardNoise["x"]
            enemyState["investigateZ"] = heardNoise["z"]
            enemyState["aiTimer"] = 4.0
        elif enemyState["aiState"] == "CHASE" and heardNoise is not None and heardScore > veryLoudThreshold:
            # If player makes a very loud noise while hidden, bias search toward it.
            enemyState["lastKnownPlayerX"] = heardNoise["x"]
            enemyState["lastKnownPlayerZ"] = heardNoise["z"]

    aiState = enemyState.get("aiState", "PATROL")

    def moveToward(tx, tz, speed):
        dx = tx - enemyState["x"]
        dz = tz - enemyState["z"]
        dist = math.sqrt(dx*dx + dz*dz)
        if dist < 0.001:
            return True
        if dist < 1.0:
            return True

        dirX = dx / dist
        dirZ = dz / dist
        moved = tryEnemyMove(dirX, dirZ, speed)
        if not moved:
            # If blocked, attempt a small perpendicular sidestep.
            sideX = -dirZ
            sideZ = dirX
            # Try both directions; first success wins.
            if not tryEnemyMove(sideX, sideZ, speed * 0.9):
                tryEnemyMove(-sideX, -sideZ, speed * 0.9)
        return dist < 50.0

    if aiState == "PATROL":
        # Slow patrol between waypoints.
        tx = enemyState["patrolTargetX"]
        tz = enemyState["patrolTargetZ"]
        reached = moveToward(tx, tz, enemyState["baseSpeed"])
        if reached:
            generatePatrolWaypoint()

    elif aiState == "INVESTIGATE":
        enemyState["aiTimer"] -= dt
        tx = enemyState["investigateX"]
        tz = enemyState["investigateZ"]
        reached = moveToward(tx, tz, enemyState["baseSpeed"] * 1.15)
        # If we arrive or timer runs out, start searching.
        if reached or enemyState["aiTimer"] <= 0.0:
            enemyState["aiState"] = "SEARCH"
            enemyState["searchTimer"] = 5.0
            enemyState["searchTargetX"] = tx
            enemyState["searchTargetZ"] = tz

    elif aiState == "CHASE":
        # Chase where the player actually is.
        d = calculateDistance2D(enemyState["x"], enemyState["z"], px, pz)
        chaseSpeed = enemyState["speedChasing"]
        # Fairness: don't become impossible to juke at point-blank.
        closeDist = float(enemyState.get("chaseCloseDist", 130.0))
        farDist = float(enemyState.get("chaseFarDist", 280.0))
        closeMult = float(enemyState.get("chaseCloseMult", 0.85))
        farMult = float(enemyState.get("chaseFarMult", 1.12))
        if d < closeDist:
            chaseSpeed *= closeMult
        # Scarier at distance so it closes the gap.
        elif d > farDist:
            chaseSpeed *= farMult
        moveToward(px, pz, chaseSpeed)

    elif aiState == "SEARCH":
        enemyState["searchTimer"] -= dt

        tx = enemyState.get("searchTargetX", enemyState["lastKnownPlayerX"])
        tz = enemyState.get("searchTargetZ", enemyState["lastKnownPlayerZ"])
        reached = moveToward(tx, tz, enemyState["baseSpeed"] * 1.05)

        if reached:
            baseX = enemyState["lastKnownPlayerX"]
            baseZ = enemyState["lastKnownPlayerZ"]
            enemyState["searchTargetX"] = baseX + random.uniform(-140.0, 140.0)
            enemyState["searchTargetZ"] = baseZ + random.uniform(-140.0, 140.0)

        if enemyState["searchTimer"] <= 0.0:
            enemyState["aiState"] = "PATROL"
            generatePatrolWaypoint()

    # Enemy firing system
    if enemyState.get("canFire", True) and not cheatState["godMode"]:
        fireRange = enemyState.get("fireRange", 300.0)
        fireCooldown = enemyState.get("fireCooldown", 3.0)
        currentTime = gameState.get("timeSinceStart", 0.0)
        lastFire = enemyState.get("lastFireTime", -999.0)
        
        # Can fire if: in CHASE or INVESTIGATE, player in range, line of sight, cooldown ready
        if aiState in ("CHASE", "INVESTIGATE"):
            distToPlayer = calculateDistance2D(ex, ez, px, pz)
            if distToPlayer <= fireRange and (currentTime - lastFire) >= fireCooldown:
                if canEnemySeePlayer():  # Has line of sight
                    # Fire projectile
                    projectiles.append({
                        "x": ex,
                        "y": enemyState["y"],
                        "z": ez,
                        "vx": (px - ex) / distToPlayer * enemyState.get("projectileSpeed", 4.5),
                        "vz": (pz - ez) / distToPlayer * enemyState.get("projectileSpeed", 4.5),
                        "radius": 8.0,
                        "lifetime": 5.0  # seconds
                    })
                    enemyState["lastFireTime"] = currentTime
                    print("Enemy fired projectile!")

    # Collision / attack
    if checkSphereCollision():
        if cheatState["godMode"]:
            pushAngle = math.atan2(pz - ez, px - ex)
            playerState["x"] += math.cos(pushAngle) * 10.0
            playerState["z"] += math.sin(pushAngle) * 10.0
            print("God mode: Pushed away from enemy")
        else:
            gameState["state"] = GAME_OVER
            gameState["over"] = True
            gameState["message"] = "GAME OVER! The enemy caught you!"
            print(gameState["message"])

def checkKeyCollection():
    global collectedKeyCount
    
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]
    
    for key in keys:
        if not key["collected"]:
            if realityState["current"] == NORMAL_REALITY and not key["visibleInNormal"]:
                continue
            if realityState["current"] == SHADOW_REALITY and not key["visibleInShadow"]:
                continue
            
            kx = key["x"]
            ky = key["y"]
            kz = key["z"]
            
            deltaX = px - kx
            deltaY = py - ky
            deltaZ = pz - kz
            
            distance = math.sqrt(deltaX*deltaX + deltaY*deltaY + deltaZ*deltaZ)
            
            if distance < 75.0:
                key["collected"] = True
                collectedKeyCount += 1
                print(f"Key collected! Total: {collectedKeyCount}/3")

def hasKey(keyColor):
    if keyColor == "RED":
        return keys[0]["collected"]
    elif keyColor == "BLUE":
        return keys[1]["collected"]
    elif keyColor == "GREEN":
        return keys[2]["collected"]
    return False

def checkDoorProximity():
    global nearestDoor
    nearestDoor = None
    
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]
    
    minDistance = 100.0
    
    for door in doors:
        dx = door["x"]
        dy = door["y"] + door["height"] / 2.0
        dz = door["z"]
        
        deltaX = px - dx
        deltaY = py - dy
        deltaZ = pz - dz
        
        distance = math.sqrt(deltaX*deltaX + deltaY*deltaY + deltaZ*deltaZ)
        
        if distance < minDistance and distance < 100.0:
            minDistance = distance
            nearestDoor = door
            
            if hasKey(door["requiredKey"]) and door["state"] == "LOCKED":
                door["state"] = "UNLOCKED"

def checkNoteProximity():
    global nearestNote
    nearestNote = None
    
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]
    
    minDistance = 75.0
    
    for note in notes:
        nx = note["x"]
        ny = note["y"]
        nz = note["z"]
        
        deltaX = px - nx
        deltaY = py - ny
        deltaZ = pz - nz
        
        distance = math.sqrt(deltaX*deltaX + deltaY*deltaY + deltaZ*deltaZ)
        
        if distance < minDistance:
            minDistance = distance
            nearestNote = note

def checkCodeLockProximity():
    global nearCodeLock
    
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]
    
    dx = codeLock["doorX"]
    dy = codeLock["doorY"] + codeLock["doorHeight"] / 2.0
    dz = codeLock["doorZ"]
    
    deltaX = px - dx
    deltaY = py - dy
    deltaZ = pz - dz
    
    distance = math.sqrt(deltaX*deltaX + deltaY*deltaY + deltaZ*deltaZ)
    
    nearCodeLock = (distance < 100.0)

def resetCodeInput():
    codeLock["enteredCode"] = [-1, -1, -1]
    codeLock["inputIndex"] = 0

def verifyCode():
    if codeLock["inputIndex"] == 3:
        enteredValue = (codeLock["enteredCode"][0] * 100 + 
                       codeLock["enteredCode"][1] * 10 + 
                       codeLock["enteredCode"][2])
        
        if enteredValue == codeLock["correctCode"]:
            codeLock["unlocked"] = True
            codeLock["doorOpening"] = True
            codeLock["message"] = "CODE ACCEPTED"
            codeLock["messageTimer"] = 60.0
            print("Code accepted! Final door unlocked!")
        else:
            codeLock["message"] = "INCORRECT CODE"
            codeLock["messageTimer"] = 60.0
            print(f"Wrong code: {enteredValue}")
            resetCodeInput()

def updateCodeLock():
    if codeLock["doorOpening"]:
        codeLock["doorYOffset"] += 5.0 * frameDtScale
        
        if codeLock["doorYOffset"] >= 225.0:
            codeLock["doorYOffset"] = 225.0
            codeLock["doorOpening"] = False
            codeLock["doorFullyOpen"] = True
    
    if codeLock["messageTimer"] > 0:
        codeLock["messageTimer"] -= 1.0 * frameDtScale
        if codeLock["messageTimer"] <= 0:
            codeLock["message"] = ""
    
    codeLock["blinkTimer"] += 0.05 * frameDtScale
    if codeLock["blinkTimer"] >= 0.5:
        codeLock["blinkTimer"] = 0.0
        codeLock["showBlink"] = not codeLock["showBlink"]

def updateDoors():
    for door in doors:
        if door["opening"]:
            door["yOffset"] += 5.0 * frameDtScale
            
            if door["yOffset"] >= 225.0:
                door["yOffset"] = 225.0
                door["opening"] = False
                door["fullyOpen"] = True

def openDoor(door):
    if door["state"] == "UNLOCKED" and not door["opening"] and not door["fullyOpen"]:
        door["opening"] = True
        print(f"Opening {door['requiredKey']} door...")

        # Door noise: loud and short.
        emitNoise(playerState["x"], playerState["z"], strength=140.0, ttl=1.2)

def drawDoors():
    for door in doors:
        dx = door["x"]
        dy = door["y"] + door["height"] / 2.0 + door["yOffset"]
        dz = door["z"]
        
        brightness = getTotalBrightness(dx, dy, dz)
        
        # Main door panel - VERY VISIBLE COLORS
        if door["state"] == "LOCKED":
            glColor3f(1.0 * brightness, 0.0 * brightness, 0.0 * brightness)  # BRIGHT RED
            door_label = "LOCKED"
        else:
            glColor3f(0.0 * brightness, 1.0 * brightness, 0.0 * brightness)  # BRIGHT GREEN
            door_label = "OPEN"
        
        axis = door.get("axis", "Z")

        # Build the entire door in door-local space so we can rotate it for X-walls.
        glPushMatrix()
        glTranslatef(dx, dy, dz)
        if axis == "X":
            glRotatef(90.0, 0.0, 1.0, 0.0)

        # Main door panel
        glPushMatrix()
        glScalef(door["width"] * 0.95, door["height"] * 0.95, door["thickness"])
        glutSolidCube(1.0)
        glPopMatrix()

        # Door window (upper part)
        glColor3f(0.1 * brightness, 0.15 * brightness, 0.25 * brightness)
        glPushMatrix()
        glTranslatef(0.0, door["height"] * 0.2, door["thickness"] / 2.0 + 2.0)
        glScalef(door["width"] * 0.6, door["height"] * 0.3, 2.0)
        glutSolidCube(1.0)
        glPopMatrix()

        # Glass shine effect
        glColor4f(0.8, 0.9, 1.0, 0.2)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glPushMatrix()
        glTranslatef(-door["width"] * 0.15, door["height"] * 0.25, door["thickness"] / 2.0 + 3.0)
        glScalef(door["width"] * 0.2, door["height"] * 0.25, 1.0)
        glutSolidCube(1.0)
        glPopMatrix()
        glDisable(GL_BLEND)

        # Door handle (brass/gold)
        glColor3f(0.95 * brightness, 0.85 * brightness, 0.3 * brightness)
        glPushMatrix()
        glTranslatef(door["width"] / 2.0 - 12.0, -5.0, door["thickness"] / 2.0 + 6.0)
        quadric = gluNewQuadric()
        gluSphere(quadric, 7.0, 8, 8)
        gluDeleteQuadric(quadric)
        glPopMatrix()

        # Door frame/border
        if door["state"] == "LOCKED":
            glColor3f(1.0 * brightness, 0.3 * brightness, 0.3 * brightness)
        else:
            glColor3f(0.3 * brightness, 1.0 * brightness, 0.3 * brightness)

        glLineWidth(4.0)
        glBegin(GL_LINE_LOOP)
        w = door["width"] / 2.0
        h = door["height"] / 2.0
        glVertex3f(-w, -h, door["thickness"] / 2.0 + 1.0)
        glVertex3f(w, -h, door["thickness"] / 2.0 + 1.0)
        glVertex3f(w, h, door["thickness"] / 2.0 + 1.0)
        glVertex3f(-w, h, door["thickness"] / 2.0 + 1.0)
        glEnd()
        glLineWidth(1.0)

        glPopMatrix()

def drawKeys():
    global keyRotation
    
    for key in keys:
        if key["collected"]:
            continue
        
        currentReality = realityState["current"]
        if currentReality == NORMAL_REALITY and not key["visibleInNormal"]:
            continue
        if currentReality == SHADOW_REALITY and not key["visibleInShadow"]:
            continue
        
        kx = key["x"]
        ky = key["y"]
        kz = key["z"]
        
        brightness = getTotalBrightness(kx, ky, kz)
        
        baseR = key["colorR"] * brightness
        baseG = key["colorG"] * brightness
        baseB = key["colorB"] * brightness
        
        r, g, b = applyRealityTint(baseR, baseG, baseB)
        
        glPushMatrix()
        glTranslatef(kx, ky, kz)
        glRotatef(keyRotation, 0, 1, 0)
        
        # Key head (LARGE circular part - VERY VISIBLE)
        glColor3f(r, g, b)
        quadric = gluNewQuadric()
        gluSphere(quadric, 20.0, 16, 16)  # MUCH LARGER
        gluDeleteQuadric(quadric)
        
        # Key shaft (long elongated rectangle)
        glColor3f(r * 0.95, g * 0.95, b * 0.95)
        glPushMatrix()
        glTranslatef(28, 0, 0)  # Longer shaft
        glScalef(28.0, 10.0, 10.0)  # MUCH BIGGER shaft
        glutSolidCube(1.0)
        glPopMatrix()
        
        # Key teeth (5 larger, more obvious teeth)
        glColor3f(r * 0.85, g * 0.85, b * 0.85)  # Darker teeth for contrast
        tooth_positions = [6, 14, 22, 30, 38]
        for tooth_x in tooth_positions:
            glPushMatrix()
            glTranslatef(tooth_x, -7, 0)
            glScalef(5.0, 6.0, 10.0)  # MUCH LARGER teeth
            glutSolidCube(1.0)
            glPopMatrix()
        
        # Bright metallic shine
        glColor4f(1.0, 1.0, 1.0, 0.3)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glPushMatrix()
        glTranslatef(-10, 10, 0)
        quadric = gluNewQuadric()
        gluSphere(quadric, 12.0, 10, 10)
        gluDeleteQuadric(quadric)
        glPopMatrix()
        glDisable(GL_BLEND)
        
        glPopMatrix()

def drawNotes():
    for note in notes:
        if note["read"]:
            continue
        
        nx = note["x"]
        ny = note["y"]
        nz = note["z"]
        
        brightness = getTotalBrightness(nx, ny, nz)
        
        baseR = 1.0 * brightness
        baseG = 1.0 * brightness
        baseB = 0.0 * brightness
        
        r, g, b = applyRealityTint(baseR, baseG, baseB)
        glColor3f(r, g, b)
        
        glPushMatrix()
        glTranslatef(nx, ny, nz)
        glutSolidCube(20.0)
        glPopMatrix()

def drawPhaseWalls():
    for wall in phaseWalls:
        wx = wall["x"]
        wy = wall["y"] + wall["height"] / 2.0
        wz = wall["z"]
        
        brightness = getTotalBrightness(wx, wy, wz)
        
        currentReality = realityState["current"]
        isSolid = (currentReality == NORMAL_REALITY and wall["solidInNormal"]) or \
                  (currentReality == SHADOW_REALITY and wall["solidInShadow"])
        
        if isSolid:
            if currentReality == NORMAL_REALITY:
                baseR, baseG, baseB = 0.2, 0.2, 0.8
            else:
                baseR, baseG, baseB = 0.5, 0.0, 0.8
        else:
            baseR, baseG, baseB = 0.3, 0.3, 0.3
        
        r, g, b = applyRealityTint(baseR * brightness, baseG * brightness, baseB * brightness)
        
        if not isSolid:
            glColor4f(r, g, b, 0.3)
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        else:
            glColor3f(r, g, b)
        
        glPushMatrix()
        glTranslatef(wx, wy, wz)
        glScalef(wall["width"], wall["height"], wall["thickness"])
        glutSolidCube(1.0)
        glPopMatrix()
        
        if not isSolid:
            glDisable(GL_BLEND)

def drawCodeLockDoor():
    dx = codeLock["doorX"]
    dy = codeLock["doorY"] + codeLock["doorHeight"] / 2.0 + codeLock["doorYOffset"]
    dz = codeLock["doorZ"]
    
    brightness = getTotalBrightness(dx, dy, dz)
    
    # LOCKED - Bright RED with golden tint
    if not codeLock["unlocked"]:
        glColor3f(1.0 * brightness, 0.2 * brightness, 0.0 * brightness)  # Red-gold for locked
    # UNLOCKED - Bright GOLD/YELLOW
    else:
        glColor3f(1.0 * brightness, 0.9 * brightness, 0.0 * brightness)  # Gold for unlocked
    
    axis = codeLock.get("doorAxis", "X")

    glPushMatrix()
    glTranslatef(dx, dy, dz)
    if axis == "X":
        glRotatef(90.0, 0.0, 1.0, 0.0)
    glScalef(codeLock["doorWidth"], codeLock["doorHeight"], codeLock["doorThickness"])
    glutSolidCube(1.0)
    glPopMatrix()

def drawPlayer():
    """Draw the player as a distinctive FRONT-VIEW humanoid (different from green enemy)."""
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]

    brightness = getTotalBrightness(px, py, pz)
    skin = (1.0 * brightness, 0.82 * brightness, 0.65 * brightness)
    jacket = (0.12 * brightness, 0.35 * brightness, 0.95 * brightness)  # bright blue
    accent = (0.85 * brightness, 0.18 * brightness, 0.18 * brightness)  # red accents
    pants = (0.16 * brightness, 0.16 * brightness, 0.20 * brightness)   # dark pants
    shoes = (0.05 * brightness, 0.05 * brightness, 0.06 * brightness)

    # Scale similar to enemy, but clearly different colors
    headR = 7.0
    shoulderR = 4.0
    torsoW, torsoH, torsoD = 16.0, 26.0, 12.0
    legLen = 28.0
    legBaseR, legTopR = 4.8, 2.5

    # Draw in player-local space so the body rotates with yaw.
    glPushMatrix()
    glTranslatef(px, py, pz)
    # Model is authored facing +Z, but movement yaw=0 faces +X.
    glRotatef(playerState["yaw"] - 90.0, 0, 1, 0)

    # ========== HEAD (SPHERE) ==========
    glColor3f(*skin)
    glPushMatrix()
    glTranslatef(0.0, 20.0, 0.0)
    quadric = gluNewQuadric()
    gluSphere(quadric, headR, 16, 16)
    gluDeleteQuadric(quadric)
    glPopMatrix()

    # Hair cap (small dark band) so it doesn't look like enemy
    glColor3f(0.12 * brightness, 0.08 * brightness, 0.05 * brightness)
    glPushMatrix()
    glTranslatef(0.0, 24.0, 0.0)
    glScalef(12.0, 3.0, 12.0)
    glutSolidCube(1.0)
    glPopMatrix()

    # ========== SHOULDERS (SPHERES) ==========
    glColor3f(*accent)
    glPushMatrix()
    glTranslatef(-10.0, 18.0, 0.0)
    quadric = gluNewQuadric()
    gluSphere(quadric, shoulderR, 12, 12)
    gluDeleteQuadric(quadric)
    glPopMatrix()

    glPushMatrix()
    glTranslatef(10.0, 18.0, 0.0)
    quadric = gluNewQuadric()
    gluSphere(quadric, shoulderR, 12, 12)
    gluDeleteQuadric(quadric)
    glPopMatrix()

    # ========== TORSO (CUBOID) ==========
    glColor3f(*jacket)
    glPushMatrix()
    glTranslatef(0.0, 5.0, 0.0)
    glScalef(torsoW, torsoH, torsoD)
    glutSolidCube(1.0)
    glPopMatrix()

    # Chest stripe (small light stripe)
    glColor3f(0.95 * brightness, 0.95 * brightness, 0.95 * brightness)
    glPushMatrix()
    glTranslatef(0.0, 10.0, (torsoD / 2.0) + 1.0)
    glScalef(10.0, 4.0, 1.0)
    glutSolidCube(1.0)
    glPopMatrix()

    # Facing marker (small red block in front) so turning is obvious
    glColor3f(*accent)
    glPushMatrix()
    glTranslatef(0.0, 10.0, (torsoD / 2.0) + 5.0)
    glScalef(3.0, 3.0, 6.0)
    glutSolidCube(1.0)
    glPopMatrix()

    # ========== LEGS (TAPERED CYLINDERS) ==========
    glColor3f(*pants)
    # Left leg
    glPushMatrix()
    glTranslatef(-6.0, -10.0, 0.0)
    glRotatef(90, 1, 0, 0)
    quadric = gluNewQuadric()
    gluCylinder(quadric, legBaseR, legTopR, legLen, 12, 12)
    gluDeleteQuadric(quadric)
    glPopMatrix()

    # Right leg
    glPushMatrix()
    glTranslatef(6.0, -10.0, 0.0)
    glRotatef(90, 1, 0, 0)
    quadric = gluNewQuadric()
    gluCylinder(quadric, legBaseR, legTopR, legLen, 12, 12)
    gluDeleteQuadric(quadric)
    glPopMatrix()

    # Shoes (small blocks)
    glColor3f(*shoes)
    glPushMatrix()
    glTranslatef(-6.0, -10.0 - legLen - 2.0, 4.0)
    glScalef(8.0, 4.0, 10.0)
    glutSolidCube(1.0)
    glPopMatrix()

    glPushMatrix()
    glTranslatef(6.0, -10.0 - legLen - 2.0, 4.0)
    glScalef(8.0, 4.0, 10.0)
    glutSolidCube(1.0)
    glPopMatrix()

    glPopMatrix()

def drawEnemy():
    """Draw ZOMBIE like stick figure: Head + Shoulders + Body + Legs"""
    if not enemyState["active"]:
        return
    
    ex = enemyState["x"]
    ey = enemyState["y"]
    ez = enemyState["z"]
    
    brightness = getTotalBrightness(ex, ey, ez)
    
    # Zombie colors - green decaying
    zombieGreen = (0.4 * brightness, 0.7 * brightness, 0.3 * brightness)
    darkGreen = (0.3 * brightness, 0.5 * brightness, 0.2 * brightness)
    
    # ========== HEAD (SPHERE) - Main head ==========
    glColor3f(*zombieGreen)
    glPushMatrix()
    glTranslatef(ex, ey + 20, ez)
    quadric = gluNewQuadric()
    gluSphere(quadric, 7.0, 16, 16)
    gluDeleteQuadric(quadric)
    glPopMatrix()
    
    # ========== LEFT SHOULDER (SPHERE) ==========
    glColor3f(*darkGreen)
    glPushMatrix()
    glTranslatef(ex - 10, ey + 18, ez)
    quadric = gluNewQuadric()
    gluSphere(quadric, 4.0, 12, 12)
    gluDeleteQuadric(quadric)
    glPopMatrix()
    
    # ========== RIGHT SHOULDER (SPHERE) ==========
    glColor3f(*darkGreen)
    glPushMatrix()
    glTranslatef(ex + 10, ey + 18, ez)
    quadric = gluNewQuadric()
    gluSphere(quadric, 4.0, 12, 12)
    gluDeleteQuadric(quadric)
    glPopMatrix()
    
    # ========== TORSO (CUBOID) ==========
    glColor3f(*darkGreen)
    glPushMatrix()
    glTranslatef(ex, ey + 5, ez)
    glScalef(16.0, 26.0, 14.0)
    glutSolidCube(1.0)
    glPopMatrix()
    
    # ========== LEFT LEG (CYLINDER) ==========
    glColor3f(*darkGreen)
    glPushMatrix()
    glTranslatef(ex - 6, ey - 10, ez)
    glRotatef(90, 1, 0, 0)
    quadric = gluNewQuadric()
    gluCylinder(quadric, 5.0, 4.5, 28.0, 12, 12)
    gluDeleteQuadric(quadric)
    glPopMatrix()
    
    # ========== RIGHT LEG (CYLINDER) ==========
    glColor3f(*darkGreen)
    glPushMatrix()
    glTranslatef(ex + 6, ey - 10, ez)
    glRotatef(90, 1, 0, 0)
    quadric = gluNewQuadric()
    gluCylinder(quadric, 5.0, 4.5, 28.0, 12, 12)
    gluDeleteQuadric(quadric)
    glPopMatrix()
    
    # ========== EYES (WHITE) ==========
    glColor3f(1.0, 1.0, 1.0)
    glPushMatrix()
    glTranslatef(ex - 3, ey + 21, ez + 7)
    glScalef(2.0, 2.5, 1.0)
    glutSolidCube(1.0)
    glPopMatrix()
    
    glPushMatrix()
    glTranslatef(ex + 3, ey + 21, ez + 7)
    glScalef(2.0, 2.5, 1.0)
    glutSolidCube(1.0)
    glPopMatrix()
    
    # ========== PUPILS (BLACK) ==========
    glColor3f(0.0, 0.0, 0.0)
    glPushMatrix()
    glTranslatef(ex - 3, ey + 21, ez + 8)
    glScalef(1.0, 1.5, 0.5)
    glutSolidCube(1.0)
    glPopMatrix()
    
    glPushMatrix()
    glTranslatef(ex + 3, ey + 21, ez + 8)
    glScalef(1.0, 1.5, 0.5)
    glutSolidCube(1.0)
    glPopMatrix()


def getPlayerAABB():
    px = playerState["x"]
    pz = playerState["z"]
    rx = playerState["radiusX"]
    rz = playerState["radiusZ"]
    
    return {
        "minX": px - rx,
        "maxX": px + rx,
        "minZ": pz - rz,
        "maxZ": pz + rz
    }

def checkCollision(aabb1, aabb2):
    return (aabb1["maxX"] > aabb2["minX"] and 
            aabb1["minX"] < aabb2["maxX"] and
            aabb1["maxZ"] > aabb2["minZ"] and 
            aabb1["minZ"] < aabb2["maxZ"])

def getWallAABBs():
    walls = []

    step = roomInfo["roomSize"]
    
    for room in rooms:
        roomX = room["x"]
        roomZ = room["z"]
        wallSize = roomInfo["wallSize"]
        thickness = roomInfo["wallThickness"]
        
        hasLeftNeighbor = any(r["x"] == roomX - step and r["z"] == roomZ for r in rooms)
        hasRightNeighbor = any(r["x"] == roomX + step and r["z"] == roomZ for r in rooms)
        hasFrontNeighbor = any(r["x"] == roomX and r["z"] == roomZ - step for r in rooms)
        hasBackNeighbor = any(r["x"] == roomX and r["z"] == roomZ + step for r in rooms)
        
        doorwayW = float(roomInfo.get("doorwayWidth", 180.0))
        halfDoorway = doorwayW / 2.0

        if not hasLeftNeighbor:
            walls.append({
                "minX": roomX - wallSize - thickness,
                "maxX": roomX - wallSize + thickness,
                "minZ": roomZ - wallSize,
                "maxZ": roomZ + wallSize
            })
        
        if not hasRightNeighbor:
            walls.append({
                "minX": roomX + wallSize - thickness,
                "maxX": roomX + wallSize + thickness,
                "minZ": roomZ - wallSize,
                "maxZ": roomZ + wallSize
            })
        else:
            # Shared wall (drawn once per adjacency): add wall segments with a doorway gap.
            xWall = roomX + wallSize
            walls.append({
                "minX": xWall - thickness,
                "maxX": xWall + thickness,
                "minZ": roomZ - wallSize,
                "maxZ": roomZ - halfDoorway
            })
            walls.append({
                "minX": xWall - thickness,
                "maxX": xWall + thickness,
                "minZ": roomZ + halfDoorway,
                "maxZ": roomZ + wallSize
            })
        
        if not hasFrontNeighbor:
            walls.append({
                "minX": roomX - wallSize,
                "maxX": roomX + wallSize,
                "minZ": roomZ - wallSize - thickness,
                "maxZ": roomZ - wallSize + thickness
            })
        
        if not hasBackNeighbor:
            walls.append({
                "minX": roomX - wallSize,
                "maxX": roomX + wallSize,
                "minZ": roomZ + wallSize - thickness,
                "maxZ": roomZ + wallSize + thickness
            })
        else:
            # Shared wall (drawn once per adjacency): add wall segments with a doorway gap.
            zWall = roomZ + wallSize
            walls.append({
                "minX": roomX - wallSize,
                "maxX": roomX - halfDoorway,
                "minZ": zWall - thickness,
                "maxZ": zWall + thickness
            })
            walls.append({
                "minX": roomX + halfDoorway,
                "maxX": roomX + wallSize,
                "minZ": zWall - thickness,
                "maxZ": zWall + thickness
            })
    
    for door in doors:
        if not door["fullyOpen"]:
            axis = door.get("axis", "Z")
            if axis == "X":
                walls.append({
                    "minX": door["x"] - door["thickness"] / 2.0,
                    "maxX": door["x"] + door["thickness"] / 2.0,
                    "minZ": door["z"] - door["width"] / 2.0,
                    "maxZ": door["z"] + door["width"] / 2.0
                })
            else:
                walls.append({
                    "minX": door["x"] - door["width"] / 2.0,
                    "maxX": door["x"] + door["width"] / 2.0,
                    "minZ": door["z"] - door["thickness"] / 2.0,
                    "maxZ": door["z"] + door["thickness"] / 2.0
                })
    
    if not codeLock["doorFullyOpen"]:
        axis = codeLock.get("doorAxis", "X")
        if axis == "X":
            walls.append({
                "minX": codeLock["doorX"] - codeLock["doorThickness"] / 2.0,
                "maxX": codeLock["doorX"] + codeLock["doorThickness"] / 2.0,
                "minZ": codeLock["doorZ"] - codeLock["doorWidth"] / 2.0,
                "maxZ": codeLock["doorZ"] + codeLock["doorWidth"] / 2.0
            })
        else:
            walls.append({
                "minX": codeLock["doorX"] - codeLock["doorWidth"] / 2.0,
                "maxX": codeLock["doorX"] + codeLock["doorWidth"] / 2.0,
                "minZ": codeLock["doorZ"] - codeLock["doorThickness"] / 2.0,
                "maxZ": codeLock["doorZ"] + codeLock["doorThickness"] / 2.0
            })
    
    for phaseWall in phaseWalls:
        shouldBesolid = False
        if realityState["current"] == NORMAL_REALITY and phaseWall["solidInNormal"]:
            shouldBesolid = True
        elif realityState["current"] == SHADOW_REALITY and phaseWall["solidInShadow"]:
            shouldBesolid = True
        
        if shouldBesolid:
            walls.append({
                "minX": phaseWall["x"] - phaseWall["width"] / 2.0,
                "maxX": phaseWall["x"] + phaseWall["width"] / 2.0,
                "minZ": phaseWall["z"] - phaseWall["thickness"] / 2.0,
                "maxZ": phaseWall["z"] + phaseWall["thickness"] / 2.0
            })
    
    return walls

def tryMove(dx, dz):
    global footstepTimer
    footstepInterval = 0.25  # ~15 frames at 60 FPS
    
    if cheatState["noclip"]:
        speedMultiplier = cheatState["movementSpeedMultiplier"]
        playerState["x"] += dx * speedMultiplier
        playerState["z"] += dz * speedMultiplier
        footstepTimer += frameDt
        if footstepTimer >= footstepInterval:
            spawnFootstepParticle()
            emitNoise(playerState["x"], playerState["z"], strength=45.0, ttl=1.0)
            footstepTimer = 0.0
        return
    
    oldX = playerState["x"]
    oldZ = playerState["z"]
    
    newX = oldX + dx
    newZ = oldZ + dz
    
    playerState["x"] = newX
    playerState["z"] = newZ
    
    playerBox = getPlayerAABB()
    walls = getWallAABBs()
    
    collided = False
    for wall in walls:
        if checkCollision(playerBox, wall):
            collided = True
            break
    
    if collided:
        playerState["x"] = newX
        playerState["z"] = oldZ
        playerBox = getPlayerAABB()
        
        stillCollides = False
        for wall in walls:
            if checkCollision(playerBox, wall):
                stillCollides = True
                break
        
        if stillCollides:
            playerState["x"] = oldX
            playerState["z"] = newZ
            playerBox = getPlayerAABB()
            
            stillCollides2 = False
            for wall in walls:
                if checkCollision(playerBox, wall):
                    stillCollides2 = True
                    break
            
            if stillCollides2:
                playerState["x"] = oldX
                playerState["z"] = oldZ
    else:
        footstepTimer += frameDt
        if footstepTimer >= footstepInterval:
            spawnFootstepParticle()
            emitNoise(playerState["x"], playerState["z"], strength=38.0, ttl=1.0)
            footstepTimer = 0.0

def drawFloor():
    glBegin(GL_QUADS)
    size = 2000
    
    px = playerState["x"]
    pz = playerState["z"]
    brightness = getTotalBrightness(px, 0, pz)
    
    baseGray = 0.4
    r, g, b = applyRealityTint(baseGray * brightness, baseGray * brightness, baseGray * brightness)
    glColor3f(r, g, b)
    
    glVertex3f(-size, 0, -size)
    glVertex3f(size, 0, -size)
    glVertex3f(size, 0, size)
    glVertex3f(-size, 0, size)
    glEnd()
    
    # Add floor grid pattern for realism - DARKER LINES
    glLineWidth(2.0)
    gridGray = baseGray * brightness * 0.3
    r, g, b = applyRealityTint(gridGray, gridGray, gridGray)
    glColor3f(r, g, b)
    glBegin(GL_LINES)
    grid_spacing = 100
    for i in range(-size, size + 1, grid_spacing):
        glVertex3f(i, 0.5, -size)
        glVertex3f(i, 0.5, size)
        glVertex3f(-size, 0.5, i)
        glVertex3f(size, 0.5, i)
    glEnd()

    # Room boundary lines: makes navigation clearer without a minimap.
    boundaryStep = int(max(1.0, float(ROOM_STEP)))
    boundaryOffset = float(roomInfo.get("wallSize", ROOM_STEP / 2.0))
    boundaryGray = baseGray * brightness * 0.55
    r, g, b = applyRealityTint(boundaryGray, boundaryGray, boundaryGray)
    glLineWidth(3.5)
    glColor3f(r, g, b)
    glBegin(GL_LINES)
    for i in range(-size, size + 1, boundaryStep):
        x = float(i) + boundaryOffset
        glVertex3f(x, 0.6, -size)
        glVertex3f(x, 0.6, size)
        z = float(i) + boundaryOffset
        glVertex3f(-size, 0.6, z)
        glVertex3f(size, 0.6, z)
    glEnd()
    glLineWidth(1.0)

def drawRoom(roomX, roomZ):
    glPushMatrix()
    glTranslatef(roomX, 0, roomZ)
    
    wallSize = roomInfo["wallSize"]
    thickness = roomInfo["wallThickness"]
    height = roomInfo["height"]
    doorwayW = float(roomInfo.get("doorwayWidth", 180.0))
    halfDoorway = doorwayW / 2.0
    
    step = roomInfo["roomSize"]
    hasLeftNeighbor = any(r["x"] == roomX - step and r["z"] == roomZ for r in rooms)
    hasRightNeighbor = any(r["x"] == roomX + step and r["z"] == roomZ for r in rooms)
    hasFrontNeighbor = any(r["x"] == roomX and r["z"] == roomZ - step for r in rooms)
    hasBackNeighbor = any(r["x"] == roomX and r["z"] == roomZ + step for r in rooms)
    
    # BRICK WALL COLOR - more realistic
    baseR, baseG, baseB = 0.45, 0.22, 0.12  # Brown/brick color
    
    if not hasLeftNeighbor:
        wallX = roomX - wallSize
        wallZ_center = roomZ
        brightness = getTotalBrightness(wallX, height/2, wallZ_center)
        r, g, b = applyRealityTint(baseR * brightness, baseG * brightness, baseB * brightness)
        glColor3f(r, g, b)
        glPushMatrix()
        glTranslatef(-wallSize, height/2, 0)
        glScalef(thickness, height, wallSize*2)
        glutSolidCube(1.0)
        glPopMatrix()
        
        # Draw brick pattern lines
        glColor3f((baseR - 0.15) * brightness, (baseG - 0.1) * brightness, (baseB - 0.08) * brightness)
        glLineWidth(1.5)
        glBegin(GL_LINES)
        for i in range(0, int(wallSize*2), 40):
            glVertex3f(-wallSize - thickness/2, 20, -wallSize + i)
            glVertex3f(-wallSize + thickness/2, 20, -wallSize + i)
            glVertex3f(-wallSize - thickness/2, 60, -wallSize + i)
            glVertex3f(-wallSize + thickness/2, 60, -wallSize + i)
        glEnd()
        glLineWidth(1.0)
    
    if not hasRightNeighbor:
        wallX = roomX + wallSize
        wallZ_center = roomZ
        brightness = getTotalBrightness(wallX, height/2, wallZ_center)
        r, g, b = applyRealityTint(baseR * brightness, baseG * brightness, baseB * brightness)
        glColor3f(r, g, b)
        glPushMatrix()
        glTranslatef(wallSize, height/2, 0)
        glScalef(thickness, height, wallSize*2)
        glutSolidCube(1.0)
        glPopMatrix()
        
        # Draw brick pattern lines
        glColor3f((baseR - 0.15) * brightness, (baseG - 0.1) * brightness, (baseB - 0.08) * brightness)
        glLineWidth(1.5)
        glBegin(GL_LINES)
        for i in range(0, int(wallSize*2), 40):
            glVertex3f(wallSize - thickness/2, 20, -wallSize + i)
            glVertex3f(wallSize + thickness/2, 20, -wallSize + i)
            glVertex3f(wallSize - thickness/2, 60, -wallSize + i)
            glVertex3f(wallSize + thickness/2, 60, -wallSize + i)
        glEnd()
        glLineWidth(1.0)
    else:
        # Shared wall (draw once per adjacency): wall segments with a doorway gap.
        wallX = roomX + wallSize
        brightness = getTotalBrightness(wallX, height/2, roomZ)
        r, g, b = applyRealityTint(baseR * brightness, baseG * brightness, baseB * brightness)
        glColor3f(r, g, b)

        segLen = wallSize - halfDoorway
        if segLen > 0:
            z1 = (-wallSize - halfDoorway) / 2.0
            z2 = (wallSize + halfDoorway) / 2.0

            glPushMatrix()
            glTranslatef(wallSize, height/2, z1)
            glScalef(thickness, height, segLen)
            glutSolidCube(1.0)
            glPopMatrix()

            glPushMatrix()
            glTranslatef(wallSize, height/2, z2)
            glScalef(thickness, height, segLen)
            glutSolidCube(1.0)
            glPopMatrix()
    
    if not hasFrontNeighbor:
        wallX_center = roomX
        wallZ = roomZ - wallSize
        brightness = getTotalBrightness(wallX_center, height/2, wallZ)
        r, g, b = applyRealityTint(baseR * brightness, baseG * brightness, baseB * brightness)
        glColor3f(r, g, b)
        glPushMatrix()
        glTranslatef(0, height/2, -wallSize)
        glScalef(wallSize*2, height, thickness)
        glutSolidCube(1.0)
        glPopMatrix()
        
        # Draw brick pattern lines
        glColor3f((baseR - 0.15) * brightness, (baseG - 0.1) * brightness, (baseB - 0.08) * brightness)
        glLineWidth(1.5)
        glBegin(GL_LINES)
        for i in range(0, int(wallSize*2), 40):
            glVertex3f(-wallSize + i, 20, -wallSize - thickness/2)
            glVertex3f(-wallSize + i, 20, -wallSize + thickness/2)
            glVertex3f(-wallSize + i, 60, -wallSize - thickness/2)
            glVertex3f(-wallSize + i, 60, -wallSize + thickness/2)
        glEnd()
        glLineWidth(1.0)
    
    if not hasBackNeighbor:
        wallX_center = roomX
        wallZ = roomZ + wallSize
        brightness = getTotalBrightness(wallX_center, height/2, wallZ)
        r, g, b = applyRealityTint(baseR * brightness, baseG * brightness, baseB * brightness)
        glColor3f(r, g, b)
        glPushMatrix()
        glTranslatef(0, height/2, wallSize)
        glScalef(wallSize*2, height, thickness)
        glutSolidCube(1.0)
        glPopMatrix()
        
        # Draw brick pattern lines
        glColor3f((baseR - 0.15) * brightness, (baseG - 0.1) * brightness, (baseB - 0.08) * brightness)
        glLineWidth(1.5)
        glBegin(GL_LINES)
        for i in range(0, int(wallSize*2), 40):
            glVertex3f(-wallSize + i, 20, wallSize - thickness/2)
            glVertex3f(-wallSize + i, 20, wallSize + thickness/2)
            glVertex3f(-wallSize + i, 60, wallSize - thickness/2)
            glVertex3f(-wallSize + i, 60, wallSize + thickness/2)
        glEnd()
        glLineWidth(1.0)
    else:
        # Shared wall (draw once per adjacency): wall segments with a doorway gap.
        wallZ = roomZ + wallSize
        brightness = getTotalBrightness(roomX, height/2, wallZ)
        r, g, b = applyRealityTint(baseR * brightness, baseG * brightness, baseB * brightness)
        glColor3f(r, g, b)

        segLen = wallSize - halfDoorway
        if segLen > 0:
            x1 = (-wallSize - halfDoorway) / 2.0
            x2 = (wallSize + halfDoorway) / 2.0

            glPushMatrix()
            glTranslatef(x1, height/2, wallSize)
            glScalef(segLen, height, thickness)
            glutSolidCube(1.0)
            glPopMatrix()

            glPushMatrix()
            glTranslatef(x2, height/2, wallSize)
            glScalef(segLen, height, thickness)
            glutSolidCube(1.0)
            glPopMatrix()
    
    # Ceiling with subtle detail
    ceilR, ceilG, ceilB = 0.4, 0.4, 0.42
    brightness = getTotalBrightness(roomX, height, roomZ)
    r, g, b = applyRealityTint(ceilR * brightness, ceilG * brightness, ceilB * brightness)
    glColor3f(r, g, b)
    glPushMatrix()
    glTranslatef(0, height, 0)
    glScalef(wallSize*2, thickness, wallSize*2)
    glutSolidCube(1.0)
    glPopMatrix()
    
    # Ceiling grid pattern
    glLineWidth(0.5)
    glColor3f(ceilR * brightness * 0.7, ceilG * brightness * 0.7, ceilB * brightness * 0.7)
    glBegin(GL_LINES)
    for i in range(-wallSize, wallSize + 1, 50):
        glVertex3f(i, height + thickness/2 + 1, -wallSize)
        glVertex3f(i, height + thickness/2 + 1, wallSize)
        glVertex3f(-wallSize, height + thickness/2 + 1, i)
        glVertex3f(wallSize, height + thickness/2 + 1, i)
    glEnd()
    glLineWidth(1.0)
    
    glPopMatrix()

def drawTestCubes():
    glPushMatrix()
    glTranslatef(200, 50, 0)
    
    brightness = getTotalBrightness(200, 50, 20)
    r, g, b = applyRealityTint(1.0 * brightness, 0.0, 0.0)
    glColor3f(r, g, b)
    glPushMatrix()
    glTranslatef(0, 0, 20)
    glutSolidCube(30)
    glPopMatrix()
    
    brightness = getTotalBrightness(200, 50, 0)
    r, g, b = applyRealityTint(0.0, 1.0 * brightness, 0.0)
    glColor3f(r, g, b)
    glPushMatrix()
    glTranslatef(0, 0, 0)
    glutSolidCube(30)
    glPopMatrix()
    
    brightness = getTotalBrightness(200, 50, -20)
    r, g, b = applyRealityTint(0.0, 0.0, 1.0 * brightness)
    glColor3f(r, g, b)
    glPushMatrix()
    glTranslatef(0, 0, -20)
    glutSolidCube(30)
    glPopMatrix()
    
    glPopMatrix()

def setupCamera():
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(45.0, 1.25, 0.1, 3000)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    
    px = playerState["x"]
    py = playerState["y"]
    pz = playerState["z"]
    yaw = playerState["yaw"]

    yawRad = math.radians(yaw)
    pitchRad = math.radians(cameraState["pitch"])

    # Forward vector ("gun"/aim direction)
    fx = math.cos(yawRad) * math.cos(pitchRad)
    fy = math.sin(pitchRad)
    fz = math.sin(yawRad) * math.cos(pitchRad)

    # Eye height roughly at upper body
    eyeY = py + 20.0

    if cameraState["mode"] == "FIRST_PERSON":
        eyeX, eyeZ = px, pz
        centerX = eyeX + fx * 100.0
        centerY = eyeY + fy * 100.0
        centerZ = eyeZ + fz * 100.0
        gluLookAt(eyeX, eyeY, eyeZ, centerX, centerY, centerZ, 0, 1, 0)
    else:
        # Third-person: behind the player. Camera yaw is managed separately (smooth-follow).
        camYawDeg = _wrapAngleDeg(cameraState.get("orbitYaw", yaw))
        camYawRad = math.radians(camYawDeg)
        backX = math.cos(camYawRad)
        backZ = math.sin(camYawRad)
        camX = px - backX * cameraState["distance"]
        camY = py + cameraState["height"]
        camZ = pz - backZ * cameraState["distance"]

        targetX = px + fx * 40.0
        targetY = eyeY + fy * 40.0
        targetZ = pz + fz * 40.0
        gluLookAt(camX, camY, camZ, targetX, targetY, targetZ, 0, 1, 0)


def specialKeyListener(key, x, y):
    # UP/DOWN arrow keys: tilt camera up/down
    if key == GLUT_KEY_UP:
        cameraState["pitch"] = min(cameraState["pitchMax"], cameraState["pitch"] + cameraState["pitchStep"])
    elif key == GLUT_KEY_DOWN:
        cameraState["pitch"] = max(cameraState["pitchMin"], cameraState["pitch"] - cameraState["pitchStep"])
    elif key == GLUT_KEY_LEFT:
        if cameraState["mode"] == "THIRD_PERSON":
            cameraState["orbitOffset"] = _wrapAngleDeg(cameraState["orbitOffset"] + cameraState["orbitStep"])
            cameraState["orbitYaw"] = _wrapAngleDeg(playerState["yaw"] + cameraState["orbitOffset"])
    elif key == GLUT_KEY_RIGHT:
        if cameraState["mode"] == "THIRD_PERSON":
            cameraState["orbitOffset"] = _wrapAngleDeg(cameraState["orbitOffset"] - cameraState["orbitStep"])
            cameraState["orbitYaw"] = _wrapAngleDeg(playerState["yaw"] + cameraState["orbitOffset"])
    elif key == GLUT_KEY_F1:
        applyDifficulty("EASY")
        print("Difficulty: EASY")
    elif key == GLUT_KEY_F2:
        applyDifficulty("NORMAL")
        print("Difficulty: NORMAL")
    elif key == GLUT_KEY_F3:
        applyDifficulty("HARD")
        print("Difficulty: HARD")
    glutPostRedisplay()


def mouseClickListener(button, state, x, y):
    # RIGHT mouse button toggles camera mode
    if button == GLUT_RIGHT_BUTTON and state == GLUT_DOWN:
        if cameraState["mode"] == "THIRD_PERSON":
            cameraState["mode"] = "FIRST_PERSON"
            print("Camera: FIRST_PERSON")
        else:
            cameraState["mode"] = "THIRD_PERSON"
            cameraState["orbitOffset"] = 0.0
            cameraState["orbitYaw"] = _wrapAngleDeg(playerState["yaw"])
            print("Camera: THIRD_PERSON")
        glutPostRedisplay()

def drawText(x, y, text, font=None, color=(1.0, 1.0, 1.0)):
    # Keep the old API (x, y, text, font) but allow optional color.
    drawTextColored(x, y, text, color=color, font=font)

def drawTextColored(x, y, text, color=(1.0, 1.0, 1.0), font=None):
    if font is None:
        font = GLUT_BITMAP_HELVETICA_18

    glDisable(GL_DEPTH_TEST)
    if len(color) == 4:
        glColor4f(color[0], color[1], color[2], color[3])
    else:
        glColor3f(color[0], color[1], color[2])

    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)

    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

def getBitmapTextWidth(text, font=GLUT_BITMAP_HELVETICA_18):
    width = 0
    for ch in text:
        width += glutBitmapWidth(font, ord(ch))
    return width

def drawTextCentered(y, text, font=None, color=(1.0, 1.0, 1.0)):
    if font is None:
        font = GLUT_BITMAP_HELVETICA_18
    w = getBitmapTextWidth(text, font)
    x = 500 - (w / 2.0)
    drawTextColored(x, y, text, color=color, font=font)

def drawStrokeTextCentered(y, text, scale=0.22, color=(1.0, 1.0, 1.0), shadow=True):
    # Uses GLUT stroke fonts for a larger, cleaner title.
    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)

    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    # Compute stroke text width in font units (approx) so we can center.
    strokeWidth = 0.0
    for ch in text:
        strokeWidth += glutStrokeWidth(GLUT_STROKE_ROMAN, ord(ch))
    x = 500.0 - (strokeWidth * scale) / 2.0

    if shadow:
        glPushMatrix()
        glTranslatef(x + 3.0, y - 3.0, 0.0)
        glScalef(scale, scale, 1.0)
        glColor4f(0.0, 0.0, 0.0, 0.55)
        for ch in text:
            glutStrokeCharacter(GLUT_STROKE_ROMAN, ord(ch))
        glPopMatrix()

    glTranslatef(x, y, 0.0)
    glScalef(scale, scale, 1.0)
    if len(color) == 4:
        glColor4f(color[0], color[1], color[2], color[3])
    else:
        glColor3f(color[0], color[1], color[2])
    for ch in text:
        glutStrokeCharacter(GLUT_STROKE_ROMAN, ord(ch))

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

def resetGame():
    global collectedKeyCount, particles, footstepTimer
    global keysPressed
    
    gameState["state"] = PLAYING
    gameState["over"] = False
    gameState["message"] = ""
    gameState["startTime"] = gameState["currentTime"]
    gameState["fadingIn"] = True
    gameState["fadeAlpha"] = 0.3
    gameState["timeSinceStart"] = 0.0  # RESET GRACE PERIOD

    # Clear held inputs on reset.
    keysPressed = {}
    
    playerState["x"] = 0.0
    playerState["z"] = 0.0
    playerState["yaw"] = 0.0
    cameraState["orbitOffset"] = 0.0
    cameraState["orbitYaw"] = _wrapAngleDeg(playerState["yaw"])
    
    enemyState["x"] = float(ROOM_STEP)  # Safe viewing distance
    enemyState["z"] = float(ROOM_STEP)
    enemyState["active"] = True
    enemyState["state"] = "CHASING"
    enemyState["mode"] = "LIGHT_REACTIVE"
    enemyState["patrolTargetX"] = float(ROOM_STEP)
    enemyState["patrolTargetZ"] = float(ROOM_STEP)
    enemyState["transitionTimer"] = 0.0
    
    flashlightState["battery"] = 100.0
    flashlightState["on"] = False
    
    collectedKeyCount = 0
    for i, key in enumerate(keys):
        key["collected"] = False
        if i == 0:
            key["visibleInNormal"] = True
            key["visibleInShadow"] = False
        elif i == 1:
            key["visibleInNormal"] = False
            key["visibleInShadow"] = True
        else:
            key["visibleInNormal"] = True
            key["visibleInShadow"] = True
    
    for door in doors:
        door["state"] = "LOCKED"
        door["yOffset"] = 0.0
        door["opening"] = False
        door["fullyOpen"] = False
    
    for note in notes:
        note["read"] = False
    
    resetCodeInput()
    codeLock["unlocked"] = False
    codeLock["doorYOffset"] = 0.0
    codeLock["doorOpening"] = False
    codeLock["doorFullyOpen"] = False
    codeLock["message"] = ""
    codeLock["messageTimer"] = 0.0
    
    realityState["current"] = NORMAL_REALITY
    realityState["transitioning"] = False
    realityState["transitionProgress"] = 0.0
    realityState["flashAlpha"] = 0.0
    realityState["newClearColor"] = list(realityState["normalColor"])
    glClearColor(0.05, 0.05, 0.05, 1.0)
    _applyFogSettings()
    
    particles = []
    footstepTimer = 0
    
    cheatState["active"] = False
    cheatState["noclip"] = False
    cheatState["godMode"] = False
    cheatState["slowMotion"] = False
    cheatState["enemyFrozen"] = False
    cheatState["debugOverlay"] = False
    cheatState["timeScale"] = 1.0
    
    print("Game restarted!")

    # Re-apply difficulty tuning (keeps chosen difficulty across restarts).
    applyDifficulty(difficultyState.get("mode", "NORMAL"))

def keyboardListener(key, x, y):
    # Treat keyboard callback as a key-down event and ignore repeats while held.
    keyNorm = _normalizeKey(key)
    if keysPressed.get(keyNorm, False):
        return
    keysPressed[keyNorm] = True

    if cheatState["debugOverlay"]:
        print(f"Key pressed: {key}")
    
    if gameState["state"] == MENU:
        # Menu UI hints "Press C"; allow toggling cheats here too.
        if len(key) > 0:
            if checkCheatActivation(key):
                glutPostRedisplay()
                return

        if key == b'\r':
            gameState["state"] = PLAYING
            gameState["startTime"] = gameState["currentTime"]
            gameState["fadingIn"] = True
            gameState["fadeAlpha"] = 0.5
            gameState["timeSinceStart"] = 0.0  # RESET TIMER
            print(f"Game started! Enemy at: ({enemyState['x']:.1f}, {enemyState['z']:.1f}), TimeSinceStart: {gameState['timeSinceStart']}")
        glutPostRedisplay()
        return
    
    if gameState["state"] == GAME_OVER or gameState["state"] == ESCAPED:
        if key == b'r' or key == b'R':
            resetGame()
        glutPostRedisplay()
        return
    
    if len(key) > 0:
        if checkCheatActivation(key):
            glutPostRedisplay()
            return

    # Cheat controls (only when cheat mode is active)
    if cheatState["active"]:
        if keyNorm == b'n':
            cheatState["noclip"] = not cheatState["noclip"]
            print(f"[CHEAT] Noclip: {'ON' if cheatState['noclip'] else 'OFF'}")
            glutPostRedisplay()
            return
        if keyNorm == b'g':
            cheatState["godMode"] = not cheatState["godMode"]
            print(f"[CHEAT] God Mode: {'ON' if cheatState['godMode'] else 'OFF'}")
            glutPostRedisplay()
            return
        if keyNorm == b'b':
            cheatState["enemyFrozen"] = not cheatState["enemyFrozen"]
            print(f"[CHEAT] Enemy Frozen: {'ON' if cheatState['enemyFrozen'] else 'OFF'}")
            glutPostRedisplay()
            return
        if keyNorm == b'm':
            cheatState["slowMotion"] = not cheatState["slowMotion"]
            cheatState["timeScale"] = 0.4 if cheatState["slowMotion"] else 1.0
            print(f"[CHEAT] Slow Motion: {'ON' if cheatState['slowMotion'] else 'OFF'} ({cheatState['timeScale']:.2f}x)")
            glutPostRedisplay()
            return
        if key == b'\t':
            cheatState["debugOverlay"] = not cheatState["debugOverlay"]
            print(f"[CHEAT] Debug Overlay: {'ON' if cheatState['debugOverlay'] else 'OFF'}")
            glutPostRedisplay()
            return
        if keyNorm == b'k':
            collectAllKeys()
            updateObjective()
            glutPostRedisplay()
            return
        if keyNorm == b'p':
            autoSolveCodeLock()
            glutPostRedisplay()
            return

        # Noclip vertical movement (useful for debugging / unstucking).
        if cheatState.get("noclip", False):
            if keyNorm == b'q':
                playerState["y"] += 10.0
                glutPostRedisplay()
                return
            if keyNorm == b'z':
                playerState["y"] -= 10.0
                if playerState["y"] < 1.0:
                    playerState["y"] = 1.0
                glutPostRedisplay()
                return
        # Teleport (6-0)
        if key >= b'6' and key <= b'9':
            teleportToWaypoint(int(chr(key[0])) - 6)
            glutPostRedisplay()
            return
        if key == b'0':
            teleportToWaypoint(4)
            glutPostRedisplay()
            return
    
    if keyNorm == b'r':
        resetGame()
        glutPostRedisplay()
        return
    
    if gameState["over"]:
        return
    
    # Cheat mode toggle is handled above (C key)
    
    if key == b' ':
        toggleReality()
        glutPostRedisplay()
        return
    
    if keyNorm == b'e':
        if nearestDoor is not None:
            openDoor(nearestDoor)
        elif nearestNote is not None:
            nearestNote["read"] = True
            print(f"Note: {nearestNote['hint']}")
        glutPostRedisplay()
        return
    
    if nearCodeLock and not codeLock["unlocked"]:
        if key == b'\r':
            verifyCode()
            glutPostRedisplay()
            return
        elif key == b'\x08':
            if codeLock["inputIndex"] > 0:
                codeLock["inputIndex"] -= 1
                codeLock["enteredCode"][codeLock["inputIndex"]] = -1
            glutPostRedisplay()
            return
        elif key >= b'0' and key <= b'9':
            if codeLock["inputIndex"] < 3:
                digit = int(chr(key[0]))
                codeLock["enteredCode"][codeLock["inputIndex"]] = digit
                codeLock["inputIndex"] += 1
            glutPostRedisplay()
            return
    
    # Movement keys are now handled smoothly via key-hold in idle().
    if keyNorm in (b'w', b's', b'a', b'd'):
        glutPostRedisplay()
        return

    if keyNorm == b'f':
        flashlightState["on"] = not flashlightState["on"]
        status = "ON" if flashlightState["on"] else "OFF"
        print(f"Flashlight: {status}")
    elif key == b'\x1b':
        glutLeaveMainLoop()
        return
    
    glutPostRedisplay()


def keyboardUpListener(key, x, y):
    # Release held key.
    keyNorm = _normalizeKey(key)
    if keyNorm in keysPressed:
        keysPressed[keyNorm] = False
    glutPostRedisplay()

def mouseMotion(x, y):
    deltaX = x - mouseState["lastX"]
    playerState["yaw"] += deltaX * mouseState["sensitivity"]
    playerState["yaw"] = playerState["yaw"] % 360
    
    mouseState["lastX"] = x
    
    if abs(x - mouseState["centerX"]) > 200:
        glutWarpPointer(mouseState["centerX"], mouseState["centerY"])
        mouseState["lastX"] = mouseState["centerX"]
    
    glutPostRedisplay()

def idle():
    global keyRotation, footstepTimer, enemyProximityPulse

    _updateFrameTiming()
    dt = frameDt

    gameState["currentTime"] += dt
    enemyProximityPulse += dt
    
    updateFadeTransition()
    
    if gameState["state"] == PLAYING:
        if not gameState["over"]:
            # Smooth key-hold movement & rotation.
            _updateHeldMovement(dt)

            if cameraState["mode"] == "THIRD_PERSON":
                desiredYaw = _wrapAngleDeg(playerState["yaw"] + cameraState.get("orbitOffset", 0.0))
                currentYaw = _wrapAngleDeg(cameraState.get("orbitYaw", desiredYaw))
                d = _angleDiffDeg(currentYaw, desiredYaw)
                follow = float(cameraState.get("followStrength", 0.18)) * frameDtScale
                if follow > 1.0:
                    follow = 1.0
                cameraState["orbitYaw"] = _wrapAngleDeg(currentYaw + d * follow)

            # Track time since game started
            gameState["timeSinceStart"] += dt
            
            if flashlightState["on"] and flashlightState["battery"] > 0:
                flashlightState["battery"] -= flashlightState["drainRate"] * frameDtScale
                if flashlightState["battery"] < 0:
                    flashlightState["battery"] = 0
                    flashlightState["on"] = False

            updateNoiseEvents(dt * cheatState.get("timeScale", 1.0))
            
            updateEnemy()
            checkKeyCollection()
            checkDoorProximity()
            checkNoteProximity()
            checkCodeLockProximity()
            updateDoors()
            updateCodeLock()
            updateRealityTransition()
            updateAutoPilot()  # Update auto-pilot system
            if realityState["flashAlpha"] > 0.0 and not realityState["transitioning"]:
                realityState["flashAlpha"] = max(0.0, realityState["flashAlpha"] - (0.05 * frameDtScale))
            updateParticles()
            updateObjective()
            updateGameState()
            
            keyRotation += 2.0 * frameDtScale
            if keyRotation >= 360.0:
                keyRotation = 0.0
    
    glutPostRedisplay()

def showScreen():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glViewport(0, 0, 1000, 800)
    
    if gameState["state"] == MENU:
        drawMenu()
    elif gameState["state"] == PLAYING:
        drawGameplay()
    elif gameState["state"] == GAME_OVER:
        drawGameOver()
    elif gameState["state"] == ESCAPED:
        drawVictory()
    
    if gameState["fadeAlpha"] > 0.0:
        glDisable(GL_DEPTH_TEST)
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluOrtho2D(0, 1000, 0, 800)
        
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        
        glColor4f(0.0, 0.0, 0.0, gameState["fadeAlpha"])
        glBegin(GL_QUADS)
        glVertex2f(0, 0)
        glVertex2f(1000, 0)
        glVertex2f(1000, 800)
        glVertex2f(0, 800)
        glEnd()
        
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glEnable(GL_DEPTH_TEST)
    
    glutSwapBuffers()

def drawMenu():
    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)

    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    # Background gradient
    glBegin(GL_QUADS)
    glColor3f(0.06, 0.06, 0.09)
    glVertex2f(0, 0)
    glVertex2f(1000, 0)
    glColor3f(0.10, 0.10, 0.16)
    glVertex2f(1000, 800)
    glVertex2f(0, 800)
    glEnd()

    # Subtle vignette (edge darkening)
    glColor4f(0.0, 0.0, 0.0, 0.35)
    glBegin(GL_QUADS)
    glVertex2f(0, 0)
    glVertex2f(1000, 0)
    glVertex2f(1000, 50)
    glVertex2f(0, 50)
    glEnd()
    glBegin(GL_QUADS)
    glVertex2f(0, 750)
    glVertex2f(1000, 750)
    glVertex2f(1000, 800)
    glVertex2f(0, 800)
    glEnd()
    glBegin(GL_QUADS)
    glVertex2f(0, 0)
    glVertex2f(50, 0)
    glVertex2f(50, 800)
    glVertex2f(0, 800)
    glEnd()
    glBegin(GL_QUADS)
    glVertex2f(950, 0)
    glVertex2f(1000, 0)
    glVertex2f(1000, 800)
    glVertex2f(950, 800)
    glEnd()

    # Center panel
    panelL, panelR = 240, 760
    panelB, panelT = 200, 610
    glColor4f(0.0, 0.0, 0.0, 0.35)
    glBegin(GL_QUADS)
    glVertex2f(panelL, panelB)
    glVertex2f(panelR, panelB)
    glVertex2f(panelR, panelT)
    glVertex2f(panelL, panelT)
    glEnd()

    # Panel border highlight
    glColor4f(1.0, 1.0, 1.0, 0.10)
    glBegin(GL_LINE_LOOP)
    glVertex2f(panelL, panelB)
    glVertex2f(panelR, panelB)
    glVertex2f(panelR, panelT)
    glVertex2f(panelL, panelT)
    glEnd()

    # Title + subtitle
    drawStrokeTextCentered(540, "3D HORROR ESCAPE", scale=0.23, color=(0.95, 0.95, 1.0), shadow=True)
    drawTextCentered(485, "Press ENTER to Start", font=GLUT_BITMAP_TIMES_ROMAN_24, color=(0.92, 0.92, 0.92))

    # Controls (updated to match your current bindings)
    y = 430
    lineGap = 26
    labelColor = (0.75, 0.78, 0.86)
    valueColor = (0.95, 0.95, 0.95)
    accent = (0.95, 0.80, 0.25)

    drawTextCentered(y, "Controls", font=GLUT_BITMAP_TIMES_ROMAN_24, color=labelColor)
    y -= lineGap
    drawTextCentered(y, "W/S: Move   A/D: Turn   Mouse: Look", color=valueColor)
    y -= lineGap
    drawTextCentered(y, "UP/DOWN: Camera Pitch   LEFT/RIGHT: Camera Orbit", color=valueColor)
    y -= lineGap
    drawTextCentered(y, "Right Mouse: Toggle First/Third Person", color=valueColor)
    y -= lineGap
    drawTextCentered(y, "SPACE: Phase Shift   F: Flashlight", color=valueColor)
    y -= lineGap
    drawTextCentered(y, "E: Interact   R: Restart   ESC: Quit", color=valueColor)

    # Debug/cheat hint
    drawTextCentered(235, "Debug / Cheat: Press C", color=accent)

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

def drawGameplay():
    # Fog for 3D world only (disable before HUD so UI stays crisp).
    _applyFogSettings()
    setupCamera()
    
    drawFloor()
    
    for room in rooms:
        drawRoom(room["x"], room["z"])
    
    # Debug-only: RGB test cubes (disable for clean visuals)
    if cheatState.get("debugOverlay", False):
        drawTestCubes()
    drawKeys()
    drawNotes()
    drawPhaseWalls()
    drawDoors()
    drawCodeLockDoor()
    drawParticles()
    drawEnemy()
    # Player is drawn only in third-person mode
    if cameraState["mode"] == "THIRD_PERSON":
        drawPlayer()

    glDisable(GL_FOG)
    
    if realityState["flashAlpha"] > 0.0:
        glDisable(GL_DEPTH_TEST)
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluOrtho2D(0, 1000, 0, 800)
        
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        
        glColor4f(1.0, 1.0, 1.0, realityState["flashAlpha"])
        glBegin(GL_QUADS)
        glVertex2f(0, 0)
        glVertex2f(1000, 0)
        glVertex2f(1000, 800)
        glVertex2f(0, 800)
        glEnd()
        
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glEnable(GL_DEPTH_TEST)
    
    drawEnemyProximityWarning()
    drawDebugOverlay()
    drawCheatHUD()
    drawHUD()

def drawGameOver():
    _applyFogSettings()
    setupCamera()
    
    drawFloor()
    for room in rooms:
        drawRoom(room["x"], room["z"])
    drawEnemy()

    glDisable(GL_FOG)
    
    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)
    
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    glColor4f(0.0, 0.0, 0.0, 0.7)
    glBegin(GL_QUADS)
    glVertex2f(0, 0)
    glVertex2f(1000, 0)
    glVertex2f(1000, 800)
    glVertex2f(0, 800)
    glEnd()
    
    drawText(420, 450, "YOU DIED")
    drawText(390, 400, "Press R to Restart")
    
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

def drawVictory():
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)
    
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    elapsedTime = gameState["currentTime"] - gameState["startTime"]
    minutes = int(elapsedTime / 60)
    seconds = int(elapsedTime % 60)
    
    drawText(430, 450, "ESCAPED!")
    drawText(380, 400, f"Time: {minutes:02d}:{seconds:02d}")
    drawText(370, 350, "Press R to Play Again")
    
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

def drawDebugOverlay():
    if not cheatState["debugOverlay"]:
        return
    
    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)
    
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    glColor4f(0.0, 0.0, 0.0, 0.7)
    glBegin(GL_QUADS)
    glVertex2f(10, 100)
    glVertex2f(350, 100)
    glVertex2f(350, 350)
    glVertex2f(10, 350)
    glEnd()
    
    glColor3f(0.0, 1.0, 0.0)
    drawText(15, 335, "=== DEBUG INFO ===")
    drawText(15, 315, f"Player: ({playerState['x']:.1f}, {playerState['y']:.1f}, {playerState['z']:.1f})")
    drawText(15, 295, f"Yaw: {playerState['yaw']:.1f} deg")
    drawText(15, 275, f"Enemy: ({enemyState['x']:.1f}, {enemyState['y']:.1f}, {enemyState['z']:.1f})")
    
    if enemyState["active"]:
        px = playerState["x"]
        pz = playerState["z"]
        ex = enemyState["x"]
        ez = enemyState["z"]
        dist = math.sqrt((px-ex)**2 + (pz-ez)**2)
        drawText(15, 255, f"Distance: {dist:.1f} units")
        drawText(15, 235, f"Enemy State: {enemyState['state']}")
        drawText(15, 215, f"Enemy Mode: {enemyState['mode']}")
    else:
        drawText(15, 255, "Enemy: Inactive")
    
    realityName = "NORMAL" if realityState["current"] == NORMAL_REALITY else "SHADOW"
    drawText(15, 195, f"Reality: {realityName}")
    drawText(15, 175, f"Keys: {collectedKeyCount}/3")
    drawText(15, 155, f"Battery: {flashlightState['battery']:.1f}%")
    drawText(15, 135, f"Time Scale: {cheatState['timeScale']:.2f}x")
    drawText(15, 115, f"FPS: ~60")
    
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

def drawCheatHUD():
    if not cheatState["active"]:
        return
    
    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)
    
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    drawText(750, 770, "CHEAT MODE", color=(1.0, 1.0, 0.0))
    drawText(750, 750, "-------------------", color=(1.0, 1.0, 0.0))
    
    y = 730
    cheatColor = lambda enabled: (1.0, 1.0, 0.0) if enabled else (0.5, 0.5, 0.5)
    
    drawText(750, y, f"[N] Noclip: {'ON' if cheatState['noclip'] else 'OFF'}", color=cheatColor(cheatState["noclip"]))
    y -= 20

    drawText(750, y, f"[G] God Mode: {'ON' if cheatState['godMode'] else 'OFF'}", color=cheatColor(cheatState["godMode"]))
    y -= 20

    drawText(750, y, f"[M] Slow Mo: {'ON' if cheatState['slowMotion'] else 'OFF'}", color=cheatColor(cheatState["slowMotion"]))
    y -= 20

    drawText(750, y, "[K] Get All Keys", color=(0.5, 0.5, 0.5))
    y -= 20

    drawText(750, y, f"[TAB] Debug: {'ON' if cheatState['debugOverlay'] else 'OFF'}", color=cheatColor(cheatState["debugOverlay"]))
    y -= 20

    drawText(750, y, "[6-0] Teleport", color=(0.5, 0.5, 0.5))
    y -= 20

    drawText(750, y, f"[B] Freeze: {'ON' if cheatState['enemyFrozen'] else 'OFF'}", color=cheatColor(cheatState["enemyFrozen"]))
    y -= 20

    drawText(750, y, "[P] Solve Puzzle", color=(0.5, 0.5, 0.5))
    y -= 20

    drawText(750, y, "[Q/Z] Vertical (noclip)", color=(0.5, 0.5, 0.5))
    
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

def drawHUD():
    drawText(10, 770, f"Keys: {collectedKeyCount}/3", color=(1.0, 1.0, 1.0))

    diff = difficultyState.get("mode", "NORMAL")
    diffColor = (0.5, 1.0, 0.5) if diff == "EASY" else ((1.0, 0.6, 0.6) if diff == "HARD" else (1.0, 1.0, 1.0))
    drawText(10, 795, f"Difficulty: {diff} (F1/F2/F3)", color=diffColor)
    
    realityName = "NORMAL" if realityState["current"] == NORMAL_REALITY else "SHADOW"
    realityColor = (0.85, 0.85, 0.95) if realityState["current"] == NORMAL_REALITY else (0.9, 0.6, 1.0)
    drawText(10, 745, f"Reality: {realityName}", color=realityColor)
    
    flashStatus = "ON" if flashlightState["on"] else "OFF"
    flashColor = (1.0, 1.0, 0.8) if flashlightState["on"] else (0.75, 0.75, 0.75)
    drawText(10, 720, f"Flashlight: {flashStatus} | Battery: {flashlightState['battery']:.1f}%", color=flashColor)
    
    # Show grace period countdown
    if gameState["state"] == PLAYING and gameState["timeSinceStart"] < gameState["graceTime"]:
        remainingTime = gameState["graceTime"] - gameState["timeSinceStart"]
        drawText(10, 690, f"SAFE PERIOD: {remainingTime:.1f}s (Enemy inactive)", color=(0.0, 1.0, 1.0))
    
    # Show objective at top center
    if autoPilotState["active"]:
        drawTextCentered(770, f"AUTO-PILOT: {autoPilotState['message']}", color=(1.0, 1.0, 0.0))
    else:
        drawTextCentered(770, f"Objective: {gameState['currentObjective']}", color=(1.0, 1.0, 0.0))
    
    if nearestDoor is not None:
        if nearestDoor["state"] == "UNLOCKED":
            if not nearestDoor["fullyOpen"] and not nearestDoor["opening"]:
                drawTextCentered(400, "E: Open Door", color=(0.25, 1.0, 0.25))
            elif nearestDoor["opening"]:
                drawTextCentered(400, "Door Opening...", color=(0.85, 0.85, 0.85))
        else:
            drawTextCentered(400, f"LOCKED: Need {nearestDoor['requiredKey']} Key", color=(1.0, 0.25, 0.25))
    
    if nearestNote is not None:
        if not nearestNote["read"]:
            drawTextCentered(370, "E: Read Note", color=(1.0, 1.0, 0.25))
        else:
            drawTextCentered(370, nearestNote["hint"], color=(1.0, 1.0, 0.25))
    
    if nearCodeLock and not codeLock["unlocked"]:
        drawTextCentered(450, "ENTER CODE", color=(1.0, 1.0, 0.25))
        
        codeDisplay = ""
        for i in range(3):
            if codeLock["enteredCode"][i] != -1:
                codeDisplay += str(codeLock["enteredCode"][i]) + " "
            else:
                if i == codeLock["inputIndex"] and codeLock["showBlink"]:
                    codeDisplay += "_ "
                else:
                    codeDisplay += "_ "
        
        drawTextCentered(420, codeDisplay, color=(1.0, 1.0, 1.0))
        drawTextCentered(390, "0-9: Input   Enter: Submit   Backspace: Delete", color=(0.85, 0.85, 0.85))
    
    if codeLock["message"] != "":
        msgColor = (0.25, 1.0, 0.25) if "ACCEPT" in codeLock["message"] else (1.0, 0.25, 0.25)
        drawTextCentered(360, codeLock["message"], color=msgColor)
    
    if gameState["over"]:
        drawTextCentered(400, "GAME OVER!", color=(1.0, 0.25, 0.25))
        drawTextCentered(370, "The enemy caught you!", color=(1.0, 1.0, 1.0))
        drawTextCentered(340, "Press R to Restart", color=(1.0, 1.0, 0.25))

def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(1000, 800)
    glutInitWindowPosition(0, 0)
    glutCreateWindow(b"Features 1+2: Multi-Room with Depth Testing")

    # Prevent key auto-repeat from spamming one-shot actions (e.g., cheat keys like K).
    # Smooth movement is handled via key-down/key-up state instead.
    try:
        glutIgnoreKeyRepeat(1)
    except Exception:
        pass
    
    init()
    
    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutKeyboardUpFunc(keyboardUpListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseClickListener)
    glutPassiveMotionFunc(mouseMotion)
    glutIdleFunc(idle)
    
    glutSetCursor(GLUT_CURSOR_NONE)
    glutWarpPointer(mouseState["centerX"], mouseState["centerY"])
    
    glutMainLoop()

if __name__ == "__main__":
    main()
