 # ====== Task 2: The Amazing Box ======
# Author: [Your Name]
# ========================================
from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import random
import math


# ===== Global Variables =====
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 500


# Points list: each point is [x, y, vx, vy, r, g, b, blink_timer]
points = []


# Global controls
speed_multiplier = 0.02
is_blinking_mode = False  # Global flag: is blinking ON or OFF?
is_frozen = False
frame_count = 0


# ===== Setup Functions =====
def setup_projection():
    glViewport(0, 0, WINDOW_WIDTH, WINDOW_HEIGHT)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    glOrtho(-250, 250, -250, 250, 0, 1)
    glMatrixMode(GL_MODELVIEW)


# ===== Draw Functions =====
def draw_boundary():
    """Draw the boundary box"""
    glColor3f(1.0, 1.0, 1.0)  # White
    glLineWidth(2)
    glBegin(GL_LINE_LOOP)
    glVertex2f(-250, -250)
    glVertex2f(250, -250)
    glVertex2f(250, 250)
    glVertex2f(-250, 250)
    glEnd()


def draw_points():
    """Draw all points"""
    glPointSize(5)
    glBegin(GL_POINTS)

    i = 0
    while i < len(points):
        point = points[i]
        x, y, vx, vy, r, g, b, blink_timer = point

        # Determine display color
        if is_blinking_mode:
            # All points blink together (synchronized)
            # Blink between color and black: 60 frames color + 60 frames black = 2 sec cycle
            if (blink_timer // 60) % 2 == 0:
                glColor3f(r, g, b)  # Show original color
            else:
                glColor3f(0.0, 0.0, 0.0)  # Show black (background)
        else:
            # Not blinking - show color always
            glColor3f(r, g, b)

        glVertex2f(x, y)
        i = i + 1

    glEnd()


# ===== Animation =====
def animate():
    global points, is_frozen, frame_count, is_blinking_mode

    frame_count = frame_count + 1

    if is_frozen:
        glutPostRedisplay()
        return

    i = 0
    while i < len(points):
        point = points[i]
        x, y, vx, vy, r, g, b, blink_timer = point

        # Update blink timer (always increment, used by all points)
        blink_timer = blink_timer + 1

        # Update position with speed multiplier
        x = x + (vx * speed_multiplier)
        y = y + (vy * speed_multiplier)

        # Bounce from walls
        if x < -250 or x > 250:
            vx = -vx
            if x < -250:
                x = -250
            elif x > 250:
                x = 250

        if y < -250 or y > 250:
            vy = -vy
            if y < -250:
                y = -250
            elif y > 250:
                y = 250

        # Update point in list
        points[i] = [x, y, vx, vy, r, g, b, blink_timer]
        i = i + 1

    glutPostRedisplay()


# ===== Display =====
def display():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glClearColor(0.0, 0.0, 0.0, 1.0)  # Black background
    glLoadIdentity()
    setup_projection()

    draw_boundary()
    draw_points()

    glutSwapBuffers()


# ===== Mouse Listener =====
def mouse_listener(button, state, x, y):
    global points, is_blinking_mode, is_frozen

    if is_frozen:
        return

    # Convert screen coordinates to OpenGL coordinates
    gl_x = (x - WINDOW_WIDTH / 2) * 500 / WINDOW_WIDTH
    gl_y = (WINDOW_HEIGHT / 2 - y) * 500 / WINDOW_HEIGHT

    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN:
        # Toggle global blinking mode
        is_blinking_mode = not is_blinking_mode
        # All points reset their blink timers for synchronized blinking
        i = 0
        while i < len(points):
            point = points[i]
            x, y, vx, vy, r, g, b, blink_timer = point
            points[i] = [x, y, vx, vy, r, g, b, 0]  # Reset timer
            i = i + 1

    elif button == GLUT_RIGHT_BUTTON and state == GLUT_DOWN:
        # Spawn new point at click location
        directions = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
        vx, vy = random.choice(directions)

        # Random color
        r = random.random()
        g = random.random()
        b = random.random()

        # Create new point: [x, y, vx, vy, r, g, b, blink_timer=0]
        # Note: blink_timer is per-point but synchronized by global is_blinking_mode
        new_point = [gl_x, gl_y, vx, vy, r, g, b, 0]
        points.append(new_point)

    glutPostRedisplay()


# ===== Keyboard Listener =====
def keyboard_listener(key, x, y):
    global is_frozen

    if key == b' ':  # Spacebar
        is_frozen = not is_frozen

    glutPostRedisplay()


# ===== Special Key Listener =====
def special_key_listener(key, x, y):
    global speed_multiplier, is_frozen

    if is_frozen:
        return

    if key == GLUT_KEY_UP:
        speed_multiplier = speed_multiplier + 0.05

    elif key == GLUT_KEY_DOWN:
        if speed_multiplier > 0.02:
            speed_multiplier = speed_multiplier - 0.05

    glutPostRedisplay()


# ===== Main =====
def main():
    glutInit()
    glutInitDisplayMode(GLUT_RGBA)
    glutInitWindowSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    glutInitWindowPosition(100, 100)
    glutCreateWindow(b"Task 2: The Amazing Box")

    glutDisplayFunc(display)
    glutIdleFunc(animate)
    glutMouseFunc(mouse_listener)
    glutKeyboardFunc(keyboard_listener)
    glutSpecialFunc(special_key_listener)

    glutMainLoop()


if __name__ == "__main__":
    main()
