import os
import sys
import runpy
import pygame

script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)

pygame.init()

WIDTH = 900
HEIGHT = 650
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Dependency Scanner")

font_path = os.path.join(script_dir, "KodeMono-Regular.ttf")

def load_font(size):
    if os.path.isfile(font_path):
        return pygame.font.Font(font_path, size)
    return pygame.font.SysFont("Trebuchet MS", size)

TITLE = load_font(24)
FONT = load_font(17)
SMALL = load_font(14)

PALETTE = {
    "BACKGROUND": (10, 12, 16),
    "TEXT": (245, 245, 250),
    "TEXT_MUTED": (130, 145, 165),
    "ACCENT": (140, 215, 255),
    "BUTTON": (40, 46, 60),
    "BUTTON_HOVER": (55, 65, 85),
    "BUTTON_BORDER": (95, 170, 255)
}

button1 = pygame.Rect(80, 520, 320, 55)
button2 = pygame.Rect(500, 520, 320, 55)

def draw_text(text, font, color, x, y):
    surf = font.render(text, True, color)
    screen.blit(surf, (x, y))

def draw_button(rect, label, hover):
    color = PALETTE["BUTTON_HOVER"] if hover else PALETTE["BUTTON"]
    
    pygame.draw.rect(screen, color, rect, border_radius=4)
    pygame.draw.rect(screen, PALETTE["BUTTON_BORDER"], rect, 1, border_radius=4)
    
    txt = FONT.render(label, True, PALETTE["TEXT"])
    screen.blit(txt, txt.get_rect(center=rect.center))

def launch_scan(filename):
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)

    try:
        runpy.run_path(os.path.join(script_dir, filename), run_name="__main__")
    except SystemExit:
        raise
    except Exception as e:
        print(f"\n[Crash Protected] Engine {filename} failed to execute:\n{e}\n")

keyword_lines = [
    "Identifies key terms", "from source files.", "",
    "Reliability: 7/10", "Speed: 9/10", "Safety: 9/10", "",
    "Returns:", "Detected dependencies", "Library names"
]

os_lines = [
    "Runs the file and", "asks the operating", "system directly.", "",
    "Reliability: 10/10", "Speed: 5/10", "Safety: 0/10", "",
    "Returns:", "Complete dependency", "chain"
]

running = True

while running:
    screen.fill(PALETTE["BACKGROUND"])

    draw_text("Please choose one of the following scans:", TITLE, PALETTE["TEXT"], 40, 35)
    draw_text("Keyword Scan", FONT, PALETTE["ACCENT"], 80, 100)
    draw_text("OS Scan", FONT, PALETTE["ACCENT"], 500, 100)

    y = 145
    for line in keyword_lines:
        draw_text(line, SMALL, PALETTE["TEXT"], 80, y)
        y += 25

    y = 145
    for line in os_lines:
        draw_text(line, SMALL, PALETTE["TEXT"], 500, y)
        y += 25

    mouse_pos = pygame.mouse.get_pos()
    draw_button(button1, "Keyword Scan", button1.collidepoint(mouse_pos))
    draw_button(button2, "OS Scan", button2.collidepoint(mouse_pos))
    
    pygame.display.flip()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
            
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1: 
                selected = None

                if button1.collidepoint(event.pos):
                    selected = "1.py"
                elif button2.collidepoint(event.pos):
                    selected = "2.py"

                if selected:
                    pygame.quit()
                    launch_scan(selected)
                    sys.exit()

pygame.quit()
sys.exit()