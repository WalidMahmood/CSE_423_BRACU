from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
from OpenGL.GLUT import GLUT_BITMAP_HELVETICA_18
import math
import random


# ============ GAME CONSTANTS ============
GRID_LENGTH = 600
WINDOW_WIDTH = 1000
WINDOW_HEIGHT = 800
GRID_SIZE = 12

WALL_HEIGHT = 35
WALL_THICKNESS = 10

# ============ GAME STATE VARIABLES ============
player_x = 0.0
player_y = 0.0
player_z = 0.0
player_angle = 0.0
player_life = 5
player_lying_down = False

game_over = False
game_score = 0
bullets_missed = 0
cheat_mode = False
cheat_follow = False
camera_mode = "third_person"

enemies = []
bullets = []

camera_angle_horizontal = 0.0
camera_height = 350.0
fovY = 90
time_elapsed = 0.0


# ============ UTILITY FUNCTIONS ============
def draw_text(x, y, text):
    """Draw text at screen position (2D overlay)"""
    glColor3f(1, 1, 1)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glRasterPos2f(x, WINDOW_HEIGHT - y)
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


def distance_3d(p1, p2):
    """Calculate 3D distance between two points"""
    dx = p1[0] - p2[0]
    dy = p1[1] - p2[1]
    dz = p1[2] - p2[2]
    return math.sqrt(dx*dx + dy*dy + dz*dz)


def distance_2d(p1, p2):
    """Calculate 2D distance (XY plane only)"""
    dx = p1[0] - p2[0]
    dy = p1[1] - p2[1]
    return math.sqrt(dx*dx + dy*dy)


# ============ DRAWING FUNCTIONS ============
def draw_player():
    """Draw the player model at player position"""
    global player_lying_down
    
    glPushMatrix()
    glTranslatef(player_x, player_y, player_z)
    
    if not player_lying_down:
        # ROTATE EVERYTHING with player angle (around Z axis)
        glRotatef(player_angle * 180 / math.pi, 0, 0, 1)
        
        # Head
        glPushMatrix()
        glColor3f(0.9, 0.9, 0.9)
        glTranslatef(0, 0, 60)
        gluSphere(gluNewQuadric(), 15, 10, 10)
        glPopMatrix()
        
        # Body
        glPushMatrix()
        glColor3f(0.6, 0.5, 0.3)
        glTranslatef(0, 0, 30)
        glutSolidCube(30)
        glPopMatrix()
        
        # Left leg
        glPushMatrix()
        glColor3f(0.2, 0.3, 0.8)
        glTranslatef(-10, 0, 0)
        glScalef(0.8, 0.8, 1.5)
        glutSolidCube(20)
        glPopMatrix()
        
        # Right leg
        glPushMatrix()
        glColor3f(0.2, 0.3, 0.8)
        glTranslatef(10, 0, 0)
        glScalef(0.8, 0.8, 1.5)
        glutSolidCube(20)
        glPopMatrix()
        
        # Left hand
        glPushMatrix()
        glColor3f(0.95, 0.8, 0.6)
        glTranslatef(-25, 0, 45)
        glRotatef(90, 1, 0, 0)
        gluCylinder(gluNewQuadric(), 8, 4, 50, 10, 10)
        glPopMatrix()
        
        # Gun - Points FORWARD along +Y axis
        glPushMatrix()
        glColor3f(0.2, 0.2, 0.2)
        glTranslatef(0, 0, 45)
        glRotatef(90, 1, 0, 0)
        gluCylinder(gluNewQuadric(), 8, 4, 50, 10, 10)
        glPopMatrix()
        
        # Right hand
        glPushMatrix()
        glColor3f(0.95, 0.8, 0.6)
        glTranslatef(25, 0, 45)
        glRotatef(90, 1, 0, 0)
        gluCylinder(gluNewQuadric(), 8, 4, 50, 10, 10)
        glPopMatrix()
        
    else:
        # Lying down
        glRotatef(90, 0, 1, 0)
        
        glPushMatrix()
        glColor3f(0.9, 0.9, 0.9)
        glTranslatef(0, 0, 40)
        gluSphere(gluNewQuadric(), 15, 10, 10)
        glPopMatrix()
        
        glPushMatrix()
        glColor3f(0.6, 0.5, 0.3)
        glTranslatef(0, 0, 0)
        glutSolidCube(30)
        glPopMatrix()
        
        glPushMatrix()
        glColor3f(0.2, 0.3, 0.8)
        glTranslatef(0, 0, -40)
        glScalef(1, 1, 2)
        glutSolidCube(20)
        glPopMatrix()
    
    glPopMatrix()


def draw_enemy(enemy_pos, scale_factor):
    """Draw enemy at given position"""
    x, y, z = enemy_pos
    
    glPushMatrix()
    glTranslatef(x, y, z)
    
    # Head - BLACK
    glPushMatrix()
    glColor3f(0.0, 0.0, 0.0)
    glTranslatef(0, 0, 35)
    gluSphere(gluNewQuadric(), 15 * scale_factor, 10, 10)
    glPopMatrix()
    
    # Body - RED
    glPushMatrix()
    glColor3f(1.0, 0.0, 0.0)
    glTranslatef(0, 0, 15)
    gluSphere(gluNewQuadric(), 20 * scale_factor, 10, 10)
    glPopMatrix()
    
    # Lower - YELLOW
    glPushMatrix()
    glColor3f(1.0, 1.0, 0.0)
    glTranslatef(0, 0, -15)
    gluSphere(gluNewQuadric(), 15 * scale_factor, 10, 10)
    glPopMatrix()
    
    glPopMatrix()


def draw_bullet(bullet_pos):
    """Draw bullet"""
    x, y, z = bullet_pos[:3]
    
    glPushMatrix()
    glTranslatef(x, y, z)
    glColor3f(1, 1, 0)
    glutSolidCube(5)
    glPopMatrix()


def draw_grid():
    """Draw dynamic checkerboard grid"""
    square_size = GRID_LENGTH / GRID_SIZE
    
    for i in range(GRID_SIZE):
        for j in range(GRID_SIZE):
            x1 = -GRID_LENGTH/2 + i * square_size
            x2 = x1 + square_size
            y1 = -GRID_LENGTH/2 + j * square_size
            y2 = y1 + square_size
            
            if (i + j) % 2 == 0:
                glColor3f(1, 1, 1)
            else:
                glColor3f(0.7, 0.5, 0.95)
            
            glBegin(GL_QUADS)
            glVertex3f(x1, y1, 0)
            glVertex3f(x2, y1, 0)
            glVertex3f(x2, y2, 0)
            glVertex3f(x1, y2, 0)
            glEnd()


def draw_boundaries():
    """Draw 4 boundary walls"""
    # Front wall
    glPushMatrix()
    glTranslatef(0, GRID_LENGTH/2, WALL_HEIGHT/2)
    glColor3f(0, 0, 1)
    glScalef(GRID_LENGTH, WALL_THICKNESS, WALL_HEIGHT)
    glutSolidCube(1)
    glPopMatrix()
    
    # Back wall
    glPushMatrix()
    glTranslatef(0, -GRID_LENGTH/2, WALL_HEIGHT/2)
    glColor3f(0, 1, 1)
    glScalef(GRID_LENGTH, WALL_THICKNESS, WALL_HEIGHT)
    glutSolidCube(1)
    glPopMatrix()
    
    # Right wall
    glPushMatrix()
    glTranslatef(GRID_LENGTH/2, 0, WALL_HEIGHT/2)
    glColor3f(0, 1, 0)
    glScalef(WALL_THICKNESS, GRID_LENGTH, WALL_HEIGHT)
    glutSolidCube(1)
    glPopMatrix()
    
    # Left wall
    glPushMatrix()
    glTranslatef(-GRID_LENGTH/2, 0, WALL_HEIGHT/2)
    glColor3f(0.5, 0.8, 1)
    glScalef(WALL_THICKNESS, GRID_LENGTH, WALL_HEIGHT)
    glutSolidCube(1)
    glPopMatrix()


# ============ GAME LOGIC FUNCTIONS ============
def spawn_enemies():
    """Initialize 5 enemies at random positions"""
    global enemies
    enemies = []
    for _ in range(5):
        spawn_distance = 150
        angle = random.uniform(0, 2 * math.pi)
        x = spawn_distance * math.cos(angle)
        y = spawn_distance * math.sin(angle)
        z = 0
        enemies.append([x, y, z])


def respawn_enemy(index):
    """Respawn a specific enemy"""
    spawn_distance = 150
    angle = random.uniform(0, 2 * math.pi)
    x = spawn_distance * math.cos(angle)
    y = spawn_distance * math.sin(angle)
    z = 0
    enemies[index] = [x, y, z]


def fire_bullet():
    """Fire bullet from gun muzzle in facing direction"""
    global bullets
    
    gun_z = player_z + 45
    muzzle_distance = 50
    
    bullet_x = player_x + muzzle_distance * math.cos(player_angle)
    bullet_y = player_y + muzzle_distance * math.sin(player_angle)
    bullet_z = gun_z
    
    speed = 8.0
    dx = speed * math.cos(player_angle)
    dy = speed * math.sin(player_angle)
    dz = 0.0
    
    bullets.append([bullet_x, bullet_y, bullet_z, dx, dy, dz])


def is_enemy_in_line_of_sight():
    """Check if enemy in 60-degree cone"""
    if not enemies:
        return False
    
    for enemy in enemies:
        dx = enemy[0] - player_x
        dy = enemy[1] - player_y
        
        enemy_angle = math.atan2(dy, dx)
        angle_diff = enemy_angle - player_angle
        
        while angle_diff > math.pi:
            angle_diff -= 2 * math.pi
        while angle_diff < -math.pi:
            angle_diff += 2 * math.pi
        
        if abs(angle_diff) < math.pi / 3:
            return True
    
    return False


def check_bullet_enemy_collision():
    """Check collisions"""
    global bullets, enemies, game_score
    
    if len(bullets) == 0:
        return
    
    bullets_to_remove = []
    enemies_to_respawn = []
    
    for b_idx in range(len(bullets)):
        bullet = bullets[b_idx]
        
        for e_idx in range(len(enemies)):
            enemy = enemies[e_idx]
            
            dist = distance_3d(bullet[:3], enemy)
            
            if dist < 60:
                bullets_to_remove.append(b_idx)
                enemies_to_respawn.append(e_idx)
                game_score += 1
                print(f"★★★ HIT! Score: {game_score}")
                break
    
    for idx in sorted(set(bullets_to_remove), reverse=True):
        if idx < len(bullets):
            bullets.pop(idx)
    
    for idx in set(enemies_to_respawn):
        respawn_enemy(idx)


def check_enemy_player_collision():
    """Check enemy-player collision"""
    global player_life, game_over, player_lying_down
    
    for idx, enemy in enumerate(enemies):
        dist = distance_3d([player_x, player_y, player_z], enemy)
        if dist < 50:
            player_life -= 1
            respawn_enemy(idx)
            if player_life <= 0:
                game_over = True
                player_lying_down = True
            return


def update_enemies():
    """Move enemies toward player"""
    global enemies
    
    for enemy in enemies:
        dx = player_x - enemy[0]
        dy = player_y - enemy[1]
        dist = math.sqrt(dx*dx + dy*dy)
        
        if dist > 5:
            speed = 0.15
            enemy[0] += (dx / dist) * speed
            enemy[1] += (dy / dist) * speed
        
        enemy[0] = max(-GRID_LENGTH/2 + 30, min(GRID_LENGTH/2 - 30, enemy[0]))
        enemy[1] = max(-GRID_LENGTH/2 + 30, min(GRID_LENGTH/2 - 30, enemy[1]))


def update_bullets():
    """Update bullets"""
    global bullets, bullets_missed
    
    to_remove = []
    
    for idx, bullet in enumerate(bullets):
        bullet[0] += bullet[3]
        bullet[1] += bullet[4]
        bullet[2] += bullet[5]
        
        if (abs(bullet[0]) > GRID_LENGTH/2 + 100 or 
            abs(bullet[1]) > GRID_LENGTH/2 + 100 or 
            bullet[2] > 400 or
            bullet[2] < -100):
            to_remove.append(idx)
            bullets_missed += 1
    
    for idx in sorted(to_remove, reverse=True):
        if idx < len(bullets):
            bullets.pop(idx)


def update_cheat_mode():
    """Cheat mode"""
    global player_angle, cheat_mode
    
    if cheat_mode:
        player_angle += 0.06
        if player_angle > 2 * math.pi:
            player_angle -= 2 * math.pi
        
        fire_bullet()


def reset_game():
    """Reset game"""
    global player_x, player_y, player_z, player_angle, player_life, player_lying_down
    global game_over, game_score, bullets_missed, bullets, cheat_mode, time_elapsed
    
    player_x = 0.0
    player_y = 0.0
    player_z = 0.0
    player_angle = 0.0
    player_life = 5
    player_lying_down = False
    game_over = False
    game_score = 0
    bullets_missed = 0
    cheat_mode = False
    time_elapsed = 0.0
    bullets = []
    spawn_enemies()


# ============ INPUT HANDLERS ============
def keyboardListener(key, x, y):
    """Keyboard input"""
    global player_x, player_y, player_angle, game_over, cheat_mode
    
    if game_over and key == b'r':
        reset_game()
        return
    
    if game_over:
        return
    
    if key == b'w':
        player_x += 12 * math.cos(player_angle)
        player_y += 12 * math.sin(player_angle)
    elif key == b's':
        player_x -= 12 * math.cos(player_angle)
        player_y -= 12 * math.sin(player_angle)
    elif key == b'a':
        player_angle -= 0.15
    elif key == b'd':
        player_angle += 0.15
    elif key == b'c':
        cheat_mode = not cheat_mode
        print(f"\n>>> CHEAT MODE: {'ON' if cheat_mode else 'OFF'}\n")
    
    player_x = max(-GRID_LENGTH/2 + 30, min(GRID_LENGTH/2 - 30, player_x))
    player_y = max(-GRID_LENGTH/2 + 30, min(GRID_LENGTH/2 - 30, player_y))


def specialKeyListener(key, x, y):
    """Special keys"""
    global camera_angle_horizontal, camera_height
    
    if key == GLUT_KEY_LEFT:
        camera_angle_horizontal -= 5
    elif key == GLUT_KEY_RIGHT:
        camera_angle_horizontal += 5
    elif key == GLUT_KEY_UP:
        camera_height = min(camera_height + 20, 600)
    elif key == GLUT_KEY_DOWN:
        camera_height = max(camera_height - 20, 100)


def mouseListener(button, state, x, y):
    """Mouse input"""
    global camera_mode, game_over
    
    if game_over:
        return
    
    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN:
        fire_bullet()
    elif button == GLUT_RIGHT_BUTTON and state == GLUT_DOWN:
        if camera_mode == "third_person":
            camera_mode = "first_person"
        else:
            camera_mode = "third_person"


# ============ RENDERING ============
def setupCamera():
    """Camera setup"""
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(fovY, WINDOW_WIDTH / WINDOW_HEIGHT, 0.1, 1500)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    
    if camera_mode == "first_person":
        cam_x = player_x + 20 * math.cos(player_angle)
        cam_y = player_y + 20 * math.sin(player_angle)
        cam_z = player_z + 50
        
        look_x = player_x + 100 * math.cos(player_angle)
        look_y = player_y + 100 * math.sin(player_angle)
        look_z = player_z + 50
        
        gluLookAt(cam_x, cam_y, cam_z, look_x, look_y, look_z, 0, 0, 1)
    else:
        cam_distance = 450
        cam_x = cam_distance * math.cos(math.radians(camera_angle_horizontal))
        cam_y = cam_distance * math.sin(math.radians(camera_angle_horizontal))
        cam_z = camera_height
        
        gluLookAt(cam_x, cam_y, cam_z, player_x, player_y, player_z, 0, 0, 1)


def idle():
    """Main loop"""
    global time_elapsed
    
    time_elapsed += 1/60.0
    
    if not game_over:
        update_enemies()
        update_bullets()
        check_bullet_enemy_collision()
        check_enemy_player_collision()
        update_cheat_mode()
    
    glutPostRedisplay()


def showScreen():
    """Render"""
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    
    setupCamera()
    
    draw_grid()
    draw_boundaries()
    draw_player()
    
    for idx, enemy in enumerate(enemies):
        scale = 0.7 + 0.3 * math.sin(time_elapsed * 3)
        draw_enemy(enemy, scale)
    
    for bullet in bullets:
        draw_bullet(bullet)
    
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    draw_text(10, 20, f"Life: {player_life}")
    draw_text(10, 50, f"Score: {game_score}")
    draw_text(10, 80, f"Missed: {bullets_missed}")
    draw_text(10, 110, f"Mode: {'CHEAT' if cheat_mode else 'NORMAL'}")
    draw_text(10, 140, f"Bullets: {len(bullets)}")
    draw_text(10, 170, f"Enemies: {len(enemies)}")
    
    if game_over:
        draw_text(WINDOW_WIDTH/2 - 150, WINDOW_HEIGHT/2, "GAME OVER - Press R")
    
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    
    glutSwapBuffers()


# ============ MAIN ============
def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    glutInitWindowPosition(100, 100)
    glutCreateWindow(b"Bullet Frenzy - 3D Game")
    
    glEnable(GL_DEPTH_TEST)
    glClearColor(0.1, 0.1, 0.15, 1)
    
    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutIdleFunc(idle)
    
    spawn_enemies()
    
    print("\n=== BULLET FRENZY STARTED ===")
    print("W/S - Move | A/D - Rotate | Click - Fire | C - Cheat | R - Restart\n")
    
    glutMainLoop()


if __name__ == "__main__":
    main()
