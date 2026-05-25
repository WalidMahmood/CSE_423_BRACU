# ====== Task 1: Building a House in Rainfall ======
# Author: [Your Name]
# ===========================================
from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import random


# ===== Global Variables =====
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 500
GROUND_LEVEL = -50


# Rain variables
rain_drops = []
rain_speed = 0.9  # FIXED - NEVER CHANGES
rain_angle = 0


# Colors - gradually transition
bg_r = 0.53
bg_g = 0.81
bg_b = 0.98


# House colors - FIXED, never change
house_r = 0.0      # BLACK body
house_g = 0.0
house_b = 0.0

roof_r = 1.0       # WHITE roof
roof_g = 1.0
roof_b = 1.0


# ===== Setup Functions =====
def setup_projection():
    glViewport(0, 0, WINDOW_WIDTH, WINDOW_HEIGHT)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    glOrtho(-250, 250, -250, 250, 0, 1)
    glMatrixMode(GL_MODELVIEW)


def initialize_rain():
    global rain_drops
    rain_drops = []


# ===== Draw Functions =====
def draw_ground():
    glColor3f(0.25, 0.45, 0.25)
    glBegin(GL_TRIANGLES)
    glVertex2f(-250, -250)
    glVertex2f(250, -250)
    glVertex2f(-250, GROUND_LEVEL)
    glVertex2f(250, -250)
    glVertex2f(250, GROUND_LEVEL)
    glVertex2f(-250, GROUND_LEVEL)
    glEnd()

    glColor3f(0.15, 0.35, 0.15)
    glLineWidth(3)
    glBegin(GL_LINES)
    glVertex2f(-250, GROUND_LEVEL)
    glVertex2f(250, GROUND_LEVEL)
    glEnd()


def draw_trees():
    glColor3f(0.5, 0.85, 0.5)

    glBegin(GL_TRIANGLES)
    glVertex2f(-240, GROUND_LEVEL)
    glVertex2f(-210, GROUND_LEVEL)
    glVertex2f(-225, 35)
    glEnd()

    glBegin(GL_TRIANGLES)
    glVertex2f(-200, GROUND_LEVEL)
    glVertex2f(-170, GROUND_LEVEL)
    glVertex2f(-185, 40)
    glEnd()

    glBegin(GL_TRIANGLES)
    glVertex2f(-160, GROUND_LEVEL)
    glVertex2f(-130, GROUND_LEVEL)
    glVertex2f(-145, 35)
    glEnd()

    glBegin(GL_TRIANGLES)
    glVertex2f(-120, GROUND_LEVEL)
    glVertex2f(-95, GROUND_LEVEL)
    glVertex2f(-107, 38)
    glEnd()

    glBegin(GL_TRIANGLES)
    glVertex2f(95, GROUND_LEVEL)
    glVertex2f(120, GROUND_LEVEL)
    glVertex2f(107, 38)
    glEnd()

    glBegin(GL_TRIANGLES)
    glVertex2f(130, GROUND_LEVEL)
    glVertex2f(160, GROUND_LEVEL)
    glVertex2f(145, 35)
    glEnd()

    glBegin(GL_TRIANGLES)
    glVertex2f(170, GROUND_LEVEL)
    glVertex2f(200, GROUND_LEVEL)
    glVertex2f(185, 40)
    glEnd()

    glBegin(GL_TRIANGLES)
    glVertex2f(210, GROUND_LEVEL)
    glVertex2f(240, GROUND_LEVEL)
    glVertex2f(225, 35)
    glEnd()


def draw_house():
    # House body - FIXED BLACK COLOR
    glColor3f(house_r, house_g, house_b)
    glBegin(GL_TRIANGLES)
    glVertex2f(-80, GROUND_LEVEL)
    glVertex2f(80, GROUND_LEVEL)
    glVertex2f(-80, 80)
    glVertex2f(80, GROUND_LEVEL)
    glVertex2f(80, 80)
    glVertex2f(-80, 80)
    glEnd()

    # Roof - FIXED WHITE COLOR
    glColor3f(roof_r, roof_g, roof_b)
    glBegin(GL_TRIANGLES)
    glVertex2f(-90, 80)
    glVertex2f(90, 80)
    glVertex2f(0, 150)
    glEnd()

    # Door
    glColor3f(0.4, 0.25, 0.1)
    glLineWidth(2)
    glBegin(GL_LINES)
    glVertex2f(-15, GROUND_LEVEL)
    glVertex2f(-15, 10)
    glVertex2f(15, GROUND_LEVEL)
    glVertex2f(15, 10)
    glVertex2f(-15, 10)
    glVertex2f(15, 10)
    glEnd()

    # Window
    glColor3f(0.68, 0.85, 0.90)
    glLineWidth(2)
    glBegin(GL_LINES)
    glVertex2f(-60, 30)
    glVertex2f(-60, 60)
    glVertex2f(-35, 30)
    glVertex2f(-35, 60)
    glVertex2f(-60, 30)
    glVertex2f(-35, 30)
    glVertex2f(-60, 60)
    glVertex2f(-35, 60)
    glVertex2f(-47.5, 30)
    glVertex2f(-47.5, 60)
    glVertex2f(-60, 45)
    glVertex2f(-35, 45)
    glEnd()


def draw_rain():
    glColor3f(0.58, 0.0, 0.83)
    glLineWidth(1)

    i = 0
    while i < len(rain_drops):
        drop = rain_drops[i]
        x = drop[0]
        y = drop[1]

        glBegin(GL_LINES)

        rand_var = random.randint(-2, 2)
        drop_angle = rain_angle + rand_var
        x_offset = (drop_angle / 45.0) * 6

        glVertex2f(x, y)
        glVertex2f(x + x_offset, y - 6)

        glEnd()

        i = i + 1


# ===== Animation =====
def animate():
    global rain_drops, rain_speed, rain_angle

    # Spawn 2 drops every frame to maintain high density
    j = 0
    while j < 2:
        x = random.randint(-350, 350)
        y = 250
        rain_drops.append([x, y])
        j = j + 1

    i = 0
    while i < len(rain_drops):
        drop = rain_drops[i]

        # Move down at CONSTANT speed (NEVER changes)
        drop[1] = drop[1] - rain_speed

        # Move horizontally based on angle
        drift = (rain_angle / 45.0) * rain_speed
        drop[0] = drop[0] + drift

        # Remove when below screen
        if drop[1] < -250:
            rain_drops.pop(i)
            i = i - 1

        # Wrap horizontally
        elif drop[0] < -350:
            drop[0] = 350
        elif drop[0] > 350:
            drop[0] = -350

        i = i + 1

    glutPostRedisplay()


# ===== Display =====
def display():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glClearColor(bg_r, bg_g, bg_b, 1.0)
    glLoadIdentity()
    setup_projection()

    draw_ground()
    draw_trees()
    draw_house()
    draw_rain()

    glutSwapBuffers()


# ===== Keyboard Listeners =====
def keyboard_listener(key, x, y):
    global bg_r, bg_g, bg_b

    if key == b'd':
        # Day - gradually lighten (smooth transition)
        if bg_r < 0.53:
            bg_r = bg_r + 0.03
        if bg_g < 0.81:
            bg_g = bg_g + 0.05
        if bg_b < 0.98:
            bg_b = bg_b + 0.06

    elif key == b'n':
        # Night - gradually darken (smooth transition)
        if bg_r > 0.05:
            bg_r = bg_r - 0.03
        if bg_g > 0.05:
            bg_g = bg_g - 0.05
        if bg_b > 0.2:
            bg_b = bg_b - 0.06

    glutPostRedisplay()


def special_key_listener(key, x, y):
    global rain_angle

    if key == GLUT_KEY_LEFT:
        if rain_angle > -45:
            rain_angle = rain_angle - 2

    elif key == GLUT_KEY_RIGHT:
        if rain_angle < 45:
            rain_angle = rain_angle + 2

    glutPostRedisplay()


# ===== Main =====
def main():
    glutInit()
    glutInitDisplayMode(GLUT_RGBA)
    glutInitWindowSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    glutInitWindowPosition(100, 100)
    glutCreateWindow(b"Task 1: House in Rainfall")

    initialize_rain()

    glutDisplayFunc(display)
    glutIdleFunc(animate)
    glutKeyboardFunc(keyboard_listener)
    glutSpecialFunc(special_key_listener)

    glutMainLoop()


if __name__ == "__main__":
    main()
