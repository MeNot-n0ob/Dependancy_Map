import pygame
import random
from itertools import combinations
import sys
import os
import math
from collections import deque

script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)

PALETTE = {
    "WINDOW_BG": (10, 12, 16),
    "SIDEBAR_BG": (20, 24, 33),
    "SIDEBAR_ACCENT_LINE": (55, 65, 85),
    "INPUT_BOX_IDLE_BG": (30, 34, 46),       
    "INPUT_BOX_IDLE_BORDER": (65, 75, 95),   
    "INPUT_BOX_ACTIVE_BG": (44, 50, 68),     
    "INPUT_BOX_ACTIVE_BORDER": (130, 190, 255),
    "TEXT_PRIMARY": (245, 245, 250),
    "TEXT_MUTED": (130, 145, 165),
    "TEXT_INSTRUCTION": (140, 215, 255),
    "TEXT_PLACEHOLDER": (95, 105, 125),     
    "NODE_PINNED_BG": (150, 105, 45),        
    "NODE_PINNED_BORDER": (255, 185, 55),    
    "NODE_HAS_DEPS_BG": (45, 135, 155),      
    "NODE_HAS_DEPS_BORDER": (140, 225, 245), 
    "NODE_STANDARD_BG": (80, 92, 105),       
    "NODE_STANDARD_BORDER": (175, 190, 205), 
    "NODE_MULTI_SELECT_BG": (50, 110, 210),   
    "NODE_MULTI_SELECT_BORDER": (120, 195, 255),
    "SELECTION_BOX_RECOLOR": (100, 180, 255),
    "EDGE_ARROW": (255, 145, 45),
    "EDGE_LINE": (85, 110, 145),              
    "BTN_RESET_BG": (40, 46, 60),            
    "BTN_RESET_TEXT": (210, 225, 245),       
    "BTN_LAYOUT_RUNNING": (195, 110, 40),
    "BTN_LAYOUT_IDLE": (42, 135, 95),
    "BTN_DARK_OVERLAY": (0, 0, 0, 120) 
}

def enforce_node_to_node_collisions(nodes, selected_nodes):
    for name1, name2 in combinations(nodes.keys(), 2):
        d1, d2 = nodes[name1], nodes[name2]
        dx, dy = d1["pos"][0] - d2["pos"][0], d1["pos"][1] - d2["pos"][1]
        dist = math.hypot(dx, dy) or 1
        rigid_bound = d1["radius"] + d2["radius"] + 15 
        if dist < rigid_bound:
            overlap = rigid_bound - dist
            bx, by = (dx / dist) * overlap, (dy / dist) * overlap
            
            is_sel1 = name1 in selected_nodes
            is_sel2 = name2 in selected_nodes
            
            if is_sel1 and not is_sel2 and not d2["pinned"]:
                d2["pos"][0] -= bx; d2["pos"][1] -= by
            elif is_sel2 and not is_sel1 and not d1["pinned"]:
                d1["pos"][0] += bx; d1["pos"][1] += by
            else:
                if not d1["pinned"] and not d2["pinned"]:
                    d1["pos"][0] += bx * 0.5; d1["pos"][1] += by * 0.5
                    d2["pos"][0] -= bx * 0.5; d2["pos"][1] -= by * 0.5

def draw_arrow(surface, color, start, end, camera_pos, zoom_level, size=12):
    sx = (start[0] - camera_pos[0]) * zoom_level + 280
    sy = (start[1] - camera_pos[1]) * zoom_level
    ex = (end[0] - camera_pos[0]) * zoom_level + 280
    ey = (end[1] - camera_pos[1]) * zoom_level
    
    dx = ex - sx
    dy = ey - sy
    dist = math.hypot(dx, dy)
    if dist < 1:
        return
        
    angle = math.atan2(dy, dx)
    pos = (sx + dx * 0.76, sy + dy * 0.76)
    
    scaled_size = size * max(0.3, zoom_level)
    p1 = (pos[0] - scaled_size * math.cos(angle - math.pi / 6), pos[1] - scaled_size * math.sin(angle - math.pi / 6))
    p2 = (pos[0] - scaled_size * math.cos(angle + math.pi / 6), pos[1] - scaled_size * math.sin(angle + math.pi / 6))
    
    draw_color = color[:3]
    if len(color) == 4:
        arrow_surf = pygame.Surface((max(surface.get_width(), 1), max(surface.get_height(), 1)), pygame.SRCALPHA)
        pygame.draw.polygon(arrow_surf, color, [pos, p1, p2])
        surface.blit(arrow_surf, (0,0))
    else:
        pygame.draw.polygon(surface, draw_color, [pos, p1, p2])

def precalculate_wrapped_text(text, font, max_width):
    words = text.replace('_', ' _ ').replace('.', ' . ').split()
    lines = []
    current_line = []
    
    for word in words:
        test_line = ' '.join(current_line + [word]).replace(' _ ', '_').replace(' . ', '.')
        if font.size(test_line)[0] <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line).replace(' _ ', '_').replace(' . ', '.'))
                current_line = [word]
            else:
                lines.append(word)
                current_line = []
                
    if current_line:
        lines.append(' '.join(current_line).replace(' _ ', '_').replace(' . ', '.'))
    return lines

def render_cached_text(surface, lines, font, center, color=(255, 255, 255)):
    if not lines:
        return
    line_height = font.get_linesize()
    total_height = len(lines) * line_height
    start_y = center[1] - total_height / 2
    
    rgb_color = color[:3]
    alpha = color[3] if len(color) == 4 else None
    
    for i, line in enumerate(lines):
        txt_surface = font.render(line, True, rgb_color)
        if alpha is not None:
            txt_surface.set_alpha(alpha)
        txt_rect = txt_surface.get_rect(center=(center[0], start_y + i * line_height + line_height / 2))
        surface.blit(txt_surface, txt_rect)

def get_focused_network_elements(start_node, graph, max_depth=None):
    valid_edges = set()
    valid_nodes = {start_node}
    if max_depth == 0:
        return valid_nodes, valid_edges
        
    queue = deque([(start_node, 0)])
    visited = {start_node}
    
    while queue:
        current, current_depth = queue.popleft()
        if max_depth is not None and current_depth >= max_depth:
            continue
        if current in graph:
            for target in graph[current]:
                valid_edges.add((current, target))
                valid_nodes.add(current)
                valid_nodes.add(target)
                if target not in visited:
                    visited.add(target)
                    queue.append((target, current_depth + 1))
    return valid_nodes, valid_edges

def get_all_connected_nodes(start_node, graph):
    visited = {start_node}
    queue = deque([start_node])
    while queue:
        current = queue.popleft()
        if current in graph:
            for target in graph[current]:
                if target not in visited:
                    visited.add(target)
                    queue.append(target)
    return visited

def run_unified_ui(graph, scan_name="Dependency Scan"):
    if not graph:
        return

    pygame.init()
    width, height = 1300, 850
    screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
    pygame.display.set_caption(f"Repository Workspace - {scan_name}")
    clock = pygame.time.Clock()
    
    world_surface = pygame.Surface((width, height), pygame.SRCALPHA)
    
    # Advanced Typography Setup Engine
    def load_font(name, size):
        path = os.path.join(script_dir, name)
        if os.path.isfile(path):
            return pygame.font.Font(path, size)
        return pygame.font.SysFont("Trebuchet MS", size + 2, bold=True)

    # Bumped Font Sizes significantly for clear high-res visibility
    font_node = load_font("KodeMono-Regular.ttf", 13)
    font_ui = load_font("KodeMono-Regular.ttf", 15)
    font_sub = load_font("KodeMono-Regular.ttf", 13)
    font_header = load_font("KodeMono-Regular.ttf", 20)
    
    font_node_b = load_font("Bytesized-Regular.ttf", 14)
    font_ui_b = load_font("Bytesized-Regular.ttf", 16)

    in_degrees = {node: 0 for node in graph}
    for targets in graph.values():
        for t in targets:
            if t in in_degrees:
                in_degrees[t] += 1

    nodes = {}
    MIN_RADIUS = 46  # Scaled up node bounds to cleanly encompass larger text
    
    for node in graph:
        all_downstream = get_all_connected_nodes(node, graph)
        if node in all_downstream:
            all_downstream.remove(node) 
        
        calculated_weight_score = 0.0
        for target in all_downstream:
            has_outbound_links = len(graph.get(target, set())) > 0
            calculated_weight_score += 1.5 if has_outbound_links else 1.0
            
        radius = MIN_RADIUS + int(calculated_weight_score * 14)
        max_text_width = int(radius * 1.6)
        cached_lines = precalculate_wrapped_text(node, font_node, max_text_width)
        cached_lines_b = precalculate_wrapped_text(node, font_node_b, max_text_width)
        
        out_count = len(graph.get(node, set()))
        nodes[node] = {
            "pos": [random.randint(380, 850), random.randint(250, 700)],
            "vel": [0.0, 0.0],
            "radius": radius,
            "pinned": False,
            "cached_text": cached_lines,
            "cached_text_b": cached_lines_b,
            "has_dependencies": out_count > 0  
        }

    def calculate_center_camera(window_w, window_h):
        if not nodes:
            return [0.0, 0.0]
        sum_x = sum(d["pos"][0] for d in nodes.values())
        sum_y = sum(d["pos"][1] for d in nodes.values())
        return [(sum_x / len(nodes)) - (window_w - 280) / 2, (sum_y / len(nodes)) - window_h / 2]

    camera_pos = calculate_center_camera(width, height)
    camera_vel = [0.0, 0.0]
    friction = 0.92
    
    zoom_level = 1.0
    is_dragging_mouse = False
    is_box_selecting = False
    is_dragging_nodes = False
    box_start_pos = (0, 0)
    
    running = True
    selected_nodes = set()  
    focused_node = None       
    focused_nodes_set = set()   
    focused_edges_set = set()
    
    mouse_down_pos = (0, 0)
    click_threshold = 6  
    mouse_velocity = [0.0, 0.0]

    depth_text = ""
    depth_active = False
    committed_depth = None

    is_optimizing = False
    requirements_mode = False
    requirements_filter = "All"
    copied_successfully = False

    active_pressed_id = None
    mouse_holding_node = False

    while running:
        clock.tick(60)
        width, height = screen.get_size()
        m_current_pos = pygame.mouse.get_pos()
        is_mouse_down = pygame.mouse.get_pressed()[0]
        
        if not is_mouse_down:
            active_pressed_id = None
            mouse_holding_node = False

        if world_surface.get_size() != (width, height):
            world_surface = pygame.Surface((width, height), pygame.SRCALPHA)

        screen.fill(PALETTE["WINDOW_BG"])
        world_surface.fill((0, 0, 0, 0)) 

        # Expanded Sidebar boundary coordinates
        home_btn_rect = pygame.Rect(300, 20, 120, 40)
        input_box_rect = pygame.Rect(width - 170, height - 55, 150, 36)
        
        optimize_btn_rect = pygame.Rect(20, 410, 240, 45)
        requirements_btn_rect = pygame.Rect(20, height - 70, 240, 45)
        
        exit_btn_rect = pygame.Rect(20, 20, 110, 40)
        copy_btn_rect = pygame.Rect(150, 20, 110, 40)
        
        req_filter_all_rect = pygame.Rect(20, height - 70, 70, 45)
        req_filter_lib_rect = pygame.Rect(100, height - 70, 160, 45)

        is_hovering_depth_box = input_box_rect.collidepoint(m_current_pos)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                pygame.quit()
                sys.exit()
                
            elif event.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
                world_surface = pygame.Surface((event.w, event.h), pygame.SRCALPHA)
                
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_down_pos = event.pos  
                    if input_box_rect.collidepoint(event.pos):
                        depth_active = True
                    else:
                        depth_active = False

                    if requirements_mode:
                        if exit_btn_rect.collidepoint(event.pos): active_pressed_id = "EXIT"
                        elif copy_btn_rect.collidepoint(event.pos): active_pressed_id = "COPY"
                        elif req_filter_all_rect.collidepoint(event.pos): active_pressed_id = "REQ_ALL"
                        elif req_filter_lib_rect.collidepoint(event.pos): active_pressed_id = "REQ_LIB"
                    else:
                        if home_btn_rect.collidepoint(event.pos): active_pressed_id = "RESET_CAM"
                        elif optimize_btn_rect.collidepoint(event.pos): active_pressed_id = "OPTIMIZER"
                        elif requirements_btn_rect.collidepoint(event.pos): active_pressed_id = "REQUIREMENTS"

                    m_world_x = ((event.pos[0] - 280) / zoom_level) + camera_pos[0]
                    m_world_y = (event.pos[1] / zoom_level) + camera_pos[1]

                    clicked_node = None
                    for name, data in nodes.items():
                        dist_sq = (data["pos"][0] - m_world_x)**2 + (data["pos"][1] - m_world_y)**2
                        if dist_sq < (data["radius"] ** 2):
                            clicked_node = name
                            break

                    if clicked_node:
                        is_dragging_nodes = True
                        mouse_holding_node = True
                        if clicked_node not in selected_nodes:
                            selected_nodes = {clicked_node}
                        for s_node in selected_nodes:
                            nodes[s_node]["vel"] = [0.0, 0.0]
                    else:
                        if event.pos[0] > 280 and not input_box_rect.collidepoint(event.pos) and not home_btn_rect.collidepoint(event.pos): 
                            is_box_selecting = True
                            box_start_pos = event.pos
                            selected_nodes.clear()
                            
                elif event.button == 3:  
                    is_dragging_mouse = True
                    camera_vel = [0.0, 0.0]
                    
                elif event.button in (4, 5): 
                    if is_hovering_depth_box:
                        if event.button == 4:
                            committed_depth = 1 if committed_depth is None else committed_depth + 1
                        elif event.button == 5:
                            if committed_depth is not None:
                                committed_depth = None if committed_depth <= 1 else committed_depth - 1
                        
                        depth_text = str(committed_depth) if committed_depth is not None else ""
                        if focused_node:
                            focused_nodes_set, focused_edges_set = get_focused_network_elements(focused_node, graph, max_depth=committed_depth)
                    else:
                        old_world_x = ((event.pos[0] - 280) / zoom_level) + camera_pos[0]
                        old_world_y = (event.pos[1] / zoom_level) + camera_pos[1]
                        
                        zoom_level *= 1.1 if event.button == 4 else (1.0 / 1.1)
                        camera_pos[0] = old_world_x - ((event.pos[0] - 280) / zoom_level)
                        camera_pos[1] = old_world_y - (event.pos[1] / zoom_level)

                elif event.button == 2:
                    m_world_x = ((event.pos[0] - 280) / zoom_level) + camera_pos[0]
                    m_world_y = (event.pos[1] / zoom_level) + camera_pos[1]
                    clicked_node = None
                    for name, data in nodes.items():
                        dist_sq = (data["pos"][0] - m_world_x)**2 + (data["pos"][1] - m_world_y)**2
                        if dist_sq < (data["radius"] ** 2):
                            clicked_node = name
                            break
                    if len(selected_nodes) > 1:
                        for s_node in selected_nodes:
                            nodes[s_node]["pinned"] = True
                    elif clicked_node:
                        nodes[clicked_node]["pinned"] = not nodes[clicked_node]["pinned"]

            elif event.type == pygame.KEYDOWN:
                if depth_active:
                    if event.key == pygame.K_RETURN:
                        if depth_text.strip() == "":
                            committed_depth = None
                        else:
                            try:
                                committed_depth = int(depth_text)
                            except ValueError:
                                committed_depth = None
                        if focused_node:
                            focused_nodes_set, focused_edges_set = get_focused_network_elements(focused_node, graph, max_depth=committed_depth)
                    elif event.key == pygame.K_BACKSPACE:
                        depth_text = depth_text[:-1]
                    else:
                        if event.unicode.isdigit():
                            depth_text += event.unicode

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    is_dragging_nodes = False
                    
                    triggered_action = None
                    if requirements_mode:
                        if exit_btn_rect.collidepoint(event.pos) and active_pressed_id == "EXIT": triggered_action = "EXIT"
                        elif copy_btn_rect.collidepoint(event.pos) and active_pressed_id == "COPY": triggered_action = "COPY"
                        elif req_filter_all_rect.collidepoint(event.pos) and active_pressed_id == "REQ_ALL": triggered_action = "REQ_ALL"
                        elif req_filter_lib_rect.collidepoint(event.pos) and active_pressed_id == "REQ_LIB": triggered_action = "REQ_LIB"
                    else:
                        if home_btn_rect.collidepoint(event.pos) and active_pressed_id == "RESET_CAM": triggered_action = "RESET_CAM"
                        elif optimize_btn_rect.collidepoint(event.pos) and active_pressed_id == "OPTIMIZER": triggered_action = "OPTIMIZER"
                        elif requirements_btn_rect.collidepoint(event.pos) and active_pressed_id == "REQUIREMENTS": triggered_action = "REQUIREMENTS"

                    if triggered_action == "RESET_CAM":
                        camera_pos = calculate_center_camera(width, height)
                        camera_vel = [0.0, 0.0]
                        zoom_level = 1.0
                    elif triggered_action == "OPTIMIZER":
                        is_optimizing = not is_optimizing
                        if is_optimizing:
                            selected_nodes.clear()
                    elif triggered_action == "REQUIREMENTS":
                        requirements_mode = True
                        copied_successfully = False
                    elif triggered_action == "EXIT":
                        requirements_mode = False
                    elif triggered_action == "REQ_ALL":
                        requirements_filter = "All"
                    elif triggered_action == "REQ_LIB":
                        requirements_filter = "Libraries Only"
                    elif triggered_action == "COPY":
                        grey_nodes = [name for name, d in nodes.items() if not d["has_dependencies"]]
                        if requirements_filter == "Libraries Only":
                            grey_nodes = [name for name in grey_nodes if "." not in name]
                        try:
                            import tkinter as tk
                            root = tk.Tk()
                            root.withdraw()
                            root.clipboard_clear()
                            root.clipboard_append("\n".join(grey_nodes))
                            root.update()
                            root.destroy()
                            copied_successfully = True
                        except:
                            pass

                    active_pressed_id = None

                    if is_box_selecting:
                        is_box_selecting = False
                        x1, y1 = min(box_start_pos[0], event.pos[0]), min(box_start_pos[1], event.pos[1])
                        x2, y2 = max(box_start_pos[0], event.pos[0]), max(box_start_pos[1], event.pos[1])
                        
                        for name, data in nodes.items():
                            nx = (data["pos"][0] - camera_pos[0]) * zoom_level + 280
                            ny = (data["pos"][1] - camera_pos[1]) * zoom_level
                            if x1 <= nx <= x2 and y1 <= ny <= y2:
                                selected_nodes.add(name)
                    else:
                        if input_box_rect.collidepoint(event.pos) or event.pos[0] < 280:
                            continue
                            
                        moved_dist = math.hypot(event.pos[0] - mouse_down_pos[0], event.pos[1] - mouse_down_pos[1])
                        if moved_dist > click_threshold:
                            for s_node in selected_nodes:
                                if not nodes[s_node]["pinned"]:
                                    nodes[s_node]["vel"][0] = mouse_velocity[0]
                                    nodes[s_node]["vel"][1] = mouse_velocity[1]
                            selected_nodes.clear()
                        else:
                            m_world_x = ((event.pos[0] - 280) / zoom_level) + camera_pos[0]
                            m_world_y = (event.pos[1] / zoom_level) + camera_pos[1]
                            clicked_node = None
                            for name, data in nodes.items():
                                dist_sq = (data["pos"][0] - m_world_x)**2 + (data["pos"][1] - m_world_y)**2
                                if dist_sq < (data["radius"] ** 2):
                                    clicked_node = name
                                    break
                            
                            if clicked_node:
                                if focused_node == clicked_node:
                                    focused_node = None
                                    focused_nodes_set.clear()
                                    focused_edges_set.clear()
                                else:
                                    focused_node = clicked_node
                                    focused_nodes_set, focused_edges_set = get_focused_network_elements(clicked_node, graph, max_depth=committed_depth)
                            else:
                                if event.pos[0] > 280: 
                                    focused_node = None
                                    focused_nodes_set.clear()
                                    focused_edges_set.clear()
                                    selected_nodes.clear()
                                    
                elif event.button == 3:
                    is_dragging_mouse = False
                    
            elif event.type == pygame.MOUSEMOTION:
                mouse_velocity[0] = event.rel[0] / zoom_level
                mouse_velocity[1] = event.rel[1] / zoom_level

                if is_dragging_mouse:
                    camera_pos[0] -= event.rel[0] / zoom_level
                    camera_pos[1] -= event.rel[1] / zoom_level
                    camera_vel[0] = -event.rel[0] / zoom_level
                    camera_vel[1] = -event.rel[1] / zoom_level
                
                if selected_nodes and is_dragging_nodes:
                    for s_node in selected_nodes:
                        if not nodes[s_node]["pinned"]:
                            nodes[s_node]["pos"][0] += event.rel[0] / zoom_level
                            nodes[s_node]["pos"][1] += event.rel[1] / zoom_level

        if not is_dragging_mouse:
            camera_pos[0] += camera_vel[0]
            camera_pos[1] += camera_vel[1]
            camera_vel[0] *= friction
            camera_vel[1] *= friction
            if abs(camera_vel[0]) < 0.01: camera_vel[0] = 0.0
            if abs(camera_vel[1]) < 0.01: camera_vel[1] = 0.0

        for name, data in nodes.items():
            if name in selected_nodes and is_dragging_nodes:
                continue 
            if not data["pinned"]:
                data["pos"][0] += data["vel"][0]
                data["pos"][1] += data["vel"][1]
                data["vel"][0] *= friction
                data["vel"][1] *= friction
                if abs(data["vel"][0]) < 0.01: data["vel"][0] = 0.0
                if abs(data["vel"][1]) < 0.01: data["vel"][1] = 0.0

        mouse_velocity[0] *= 0.5
        mouse_velocity[1] *= 0.5

        forces = {name: [0.0, 0.0] for name in nodes}
        base_k = math.sqrt((1200 * 800) / len(nodes)) * 0.70

        for name1, name2 in combinations(nodes.keys(), 2):
            d1, d2 = nodes[name1], nodes[name2]
            dx = d1["pos"][0] - d2["pos"][0]
            dy = d1["pos"][1] - d2["pos"][1]
            center_dist = math.hypot(dx, dy) or 1
            
            edge_dist = center_dist - (d1["radius"] + d2["radius"])
            max_repulsion_distance = base_k * 4.0 + (d1["radius"] + d2["radius"]) * 1.5
            
            if edge_dist > max_repulsion_distance:
                continue
            if edge_dist < 1: edge_dist = 1.0

            deg1 = len(graph.get(name1, set())) + in_degrees.get(name1, 0)
            deg2 = len(graph.get(name2, set())) + in_degrees.get(name2, 0)
            
            type_modifier = 1.0
            if d1["has_dependencies"]: type_modifier *= 1.3
            if d2["has_dependencies"]: type_modifier *= 1.3
            
            size_factor = (d1["radius"] * d2["radius"]) / (MIN_RADIUS ** 2)
            base_fr = (base_k ** 2) / (edge_dist ** 1.8)
            fr = base_fr * size_factor * (1.0 + (deg1 + deg2) * 0.15) * type_modifier
            fr = min(fr, 450.0)
            
            forces[name1][0] += (dx / center_dist) * fr
            forces[name1][1] += (dy / center_dist) * fr
            forces[name2][0] -= (dx / center_dist) * fr
            forces[name2][1] -= (dy / center_dist) * fr

        if is_optimizing:
            for source, targets in graph.items():
                if source not in nodes: continue
                for target in targets:
                    if target not in nodes: continue
                    
                    d1, d2 = nodes[source], nodes[target]
                    dx = d2["pos"][0] - d1["pos"][0]
                    dy = d2["pos"][1] - d1["pos"][1]
                    center_dist = math.hypot(dx, dy) or 1
                    
                    edge_dist = center_dist - (d1["radius"] + d2["radius"])
                    if edge_dist < 1: edge_dist = 1.0
                    
                    combined_radius_mass = (d1["radius"] + d2["radius"]) / (MIN_RADIUS * 2)
                    attraction_dampener = 1.0 / (combined_radius_mass ** 1.8)
                    
                    deg_source = len(graph.get(source, set())) + in_degrees.get(source, 0)
                    deg_target = len(graph.get(target, set())) + in_degrees.get(target, 0)
                    
                    force_dampener = 1.0 / (1.0 + min(deg_source, deg_target) * 0.5)
                    fa = ((edge_dist ** 2) / base_k) * 0.22 * force_dampener * attraction_dampener
                    
                    forces[source][0] += (dx / center_dist) * fa
                    forces[source][1] += (dy / center_dist) * fa
                    forces[target][0] -= (dx / center_dist) * fa
                    forces[target][1] -= (dy / center_dist) * fa

        for name, data in nodes.items():
            if data["pinned"] or (name in selected_nodes and is_dragging_nodes): 
                continue
            fx, fy = forces[name]
            f_dist = math.hypot(fx, fy) or 1
            mass = 1.0 + (data["radius"] / MIN_RADIUS) * 2.5
            max_disp = (28.0 / mass) if is_optimizing else (10.0 / mass)
            disp = min(f_dist, max_disp)
            data["vel"][0] += (fx / f_dist) * disp
            data["vel"][1] += (fy / f_dist) * disp

        enforce_node_to_node_collisions(nodes, selected_nodes)

        for source, targets in graph.items():
            if source in nodes:
                for target in targets:
                    if target in nodes:
                        p1, p2 = nodes[source]["pos"], nodes[target]["pos"]
                        sx = (p1[0] - camera_pos[0]) * zoom_level + 280
                        sy = (p1[1] - camera_pos[1]) * zoom_level
                        ex = (p2[0] - camera_pos[0]) * zoom_level + 280
                        ey = (p2[1] - camera_pos[1]) * zoom_level
                        
                        if focused_node:
                            if (source, target) in focused_edges_set:
                                pygame.draw.line(world_surface, PALETTE["EDGE_LINE"], (sx, sy), (ex, ey), 1)
                                draw_arrow(world_surface, PALETTE["EDGE_ARROW"], p1, p2, camera_pos, zoom_level, size=13)
                        else:
                            pygame.draw.line(world_surface, PALETTE["EDGE_LINE"], (sx, sy), (ex, ey), 1)
                            draw_arrow(world_surface, PALETTE["EDGE_ARROW"], p1, p2, camera_pos, zoom_level, size=13)

        for name, data in nodes.items():
            if focused_node and name not in focused_nodes_set:
                b_col = PALETTE["NODE_PINNED_BG"] if data["pinned"] else (PALETTE["NODE_HAS_DEPS_BG"] if data["has_dependencies"] else PALETTE["NODE_STANDARD_BG"])
                r_col = PALETTE["NODE_PINNED_BORDER"] if data["pinned"] else PALETTE["NODE_STANDARD_BORDER"]
                
                scaled_x = int((data["pos"][0] - camera_pos[0]) * zoom_level + 280)
                scaled_y = int((data["pos"][1] - camera_pos[1]) * zoom_level)
                scaled_radius = int(data["radius"] * zoom_level)
                
                if scaled_x + scaled_radius > 280 and scaled_radius > 2:
                    temp_surf = pygame.Surface((scaled_radius * 2, scaled_radius * 2), pygame.SRCALPHA)
                    pygame.draw.circle(temp_surf, (b_col[0], b_col[1], b_col[2], 40), (scaled_radius, scaled_radius), scaled_radius)
                    pygame.draw.circle(temp_surf, (r_col[0], r_col[1], r_col[2], 40), (scaled_radius, scaled_radius), scaled_radius, 1)
                    world_surface.blit(temp_surf, (scaled_x - scaled_radius, scaled_y - scaled_radius))
                    
                    if scaled_radius > 14:
                        active_fnt = font_node_b if (mouse_holding_node and name in selected_nodes) else font_node
                        active_lines = data["cached_text_b"] if (mouse_holding_node and name in selected_nodes) else data["cached_text"]
                        render_cached_text(world_surface, active_lines, active_fnt, (scaled_x, scaled_y), color=(255, 255, 255, 40))

        for name, data in nodes.items():
            if not focused_node or name in focused_nodes_set:
                if name in selected_nodes and len(selected_nodes) > 1:
                    base_color = PALETTE["NODE_MULTI_SELECT_BG"]
                    border_color = PALETTE["NODE_MULTI_SELECT_BORDER"]
                else:
                    base_color = PALETTE["NODE_PINNED_BG"] if data["pinned"] else (PALETTE["NODE_HAS_DEPS_BG"] if data["has_dependencies"] else PALETTE["NODE_STANDARD_BG"])
                    border_color = PALETTE["NODE_PINNED_BORDER"] if data["pinned"] else PALETTE["NODE_STANDARD_BORDER"]
                
                scaled_x = int((data["pos"][0] - camera_pos[0]) * zoom_level + 280)
                scaled_y = int((data["pos"][1] - camera_pos[1]) * zoom_level)
                scaled_radius = int(data["radius"] * zoom_level)
                
                if scaled_x + scaled_radius > 280 and scaled_radius > 2:
                    pygame.draw.circle(world_surface, base_color, (scaled_x, scaled_y), scaled_radius)
                    border_thickness = 3 if (data["pinned"] or name in selected_nodes) else 1
                    pygame.draw.circle(world_surface, border_color, (scaled_x, scaled_y), scaled_radius, border_thickness)
                    
                    if scaled_radius > 14:
                        active_fnt = font_node_b if (mouse_holding_node and name in selected_nodes) else font_node
                        active_lines = data["cached_text_b"] if (mouse_holding_node and name in selected_nodes) else data["cached_text"]
                        render_cached_text(world_surface, active_lines, active_fnt, (scaled_x, scaled_y), color=(255, 255, 255, 255))

        if is_box_selecting:
            bx1 = min(box_start_pos[0], m_current_pos[0])
            by1 = min(box_start_pos[1], m_current_pos[1])
            bw = abs(box_start_pos[0] - m_current_pos[0])
            bh = abs(box_start_pos[1] - m_current_pos[1])
            
            box_col = PALETTE["SELECTION_BOX_RECOLOR"]
            box_surf = pygame.Surface((bw, bh), pygame.SRCALPHA)
            pygame.draw.rect(box_surf, (box_col[0], box_col[1], box_col[2], 50), (0, 0, bw, bh))
            pygame.draw.rect(box_surf, (box_col[0], box_col[1], box_col[2], 200), (0, 0, bw, bh), 2)
            world_surface.blit(box_surf, (bx1, by1))

        screen.blit(world_surface, (0, 0))

        if depth_active or is_hovering_depth_box:
            bg_input_box = PALETTE["INPUT_BOX_ACTIVE_BG"]
            border_input_box = PALETTE["INPUT_BOX_ACTIVE_BORDER"]
        else:
            bg_input_box = PALETTE["INPUT_BOX_IDLE_BG"]
            border_input_box = PALETTE["INPUT_BOX_IDLE_BORDER"]
            
        pygame.draw.rect(screen, bg_input_box, input_box_rect, border_radius=4)
        pygame.draw.rect(screen, border_input_box, input_box_rect, width=1, border_radius=4)
        
        lbl_val = depth_text if depth_text != "" else "No Limit Max"
        lbl_color = PALETTE["TEXT_PRIMARY"] if depth_text != "" else PALETTE["TEXT_PLACEHOLDER"]
        depth_surf = font_node.render(lbl_val, True, lbl_color)
        screen.blit(depth_surf, (input_box_rect.x + 12, input_box_rect.y + 10))

        pygame.draw.rect(screen, PALETTE["SIDEBAR_BG"], (0, 0, 280, height))
        pygame.draw.line(screen, PALETTE["SIDEBAR_ACCENT_LINE"], (280, 0), (280, height), 2)
        
        def draw_button_surface(target_rect, bg_color, current_id):
            pygame.draw.rect(screen, bg_color, target_rect, border_radius=4)
            if is_mouse_down and active_pressed_id == current_id and target_rect.collidepoint(m_current_pos):
                dark_surf = pygame.Surface((target_rect.width, target_rect.height), pygame.SRCALPHA)
                dark_surf.fill(PALETTE["BTN_DARK_OVERLAY"])
                screen.blit(dark_surf, (target_rect.x, target_rect.y))

        def get_btn_font(current_id, default_font, bytesized_font):
            if is_mouse_down and active_pressed_id == current_id:
                rects = {
                    "EXIT": exit_btn_rect, "COPY": copy_btn_rect, 
                    "REQ_ALL": req_filter_all_rect, "REQ_LIB": req_filter_lib_rect,
                    "RESET_CAM": home_btn_rect, "OPTIMIZER": optimize_btn_rect, 
                    "REQUIREMENTS": requirements_btn_rect
                }
                if current_id in rects and rects[current_id].collidepoint(m_current_pos):
                    return bytesized_font
            return default_font

        if requirements_mode:
            draw_button_surface(exit_btn_rect, (50, 56, 70), "EXIT")
            exit_fnt = get_btn_font("EXIT", font_ui, font_ui_b)
            exit_txt = exit_fnt.render("EXIT", True, (255, 100, 100))
            screen.blit(exit_txt, exit_txt.get_rect(center=exit_btn_rect.center))

            draw_button_surface(copy_btn_rect, (50, 56, 70), "COPY")
            copy_fnt = get_btn_font("COPY", font_ui, font_ui_b)
            copy_label = "COPY  :)" if copied_successfully else "COPY"
            copy_txt = copy_fnt.render(copy_label, True, (100, 200, 255))
            screen.blit(copy_txt, copy_txt.get_rect(center=copy_btn_rect.center))

            req_title = font_header.render("Requirements List", True, PALETTE["TEXT_PRIMARY"])
            screen.blit(req_title, (20, 85))

            grey_nodes = [name for name, d in nodes.items() if not d["has_dependencies"]]
            if requirements_filter == "Libraries Only":
                grey_nodes = [name for name in grey_nodes if "." not in name]

            list_y = 125
            for item in grey_nodes:
                if list_y + 24 > height - 90:
                    break
                item_surf = font_ui.render(f"• {item}", True, PALETTE["TEXT_PRIMARY"])
                screen.blit(item_surf, (20, list_y))
                list_y += 26

            all_bg = (60, 80, 110) if requirements_filter == "All" else PALETTE["BTN_RESET_BG"]
            draw_button_surface(req_filter_all_rect, all_bg, "REQ_ALL")
            all_fnt = get_btn_font("REQ_ALL", font_ui, font_ui_b)
            all_txt = all_fnt.render("All", True, PALETTE["TEXT_PRIMARY"])
            screen.blit(all_txt, all_txt.get_rect(center=req_filter_all_rect.center))

            lib_bg = (60, 80, 110) if requirements_filter == "Libraries Only" else PALETTE["BTN_RESET_BG"]
            draw_button_surface(req_filter_lib_rect, lib_bg, "REQ_LIB")
            lib_fnt = get_btn_font("REQ_LIB", font_ui, font_ui_b)
            lib_txt = lib_fnt.render("Libraries Only", True, PALETTE["TEXT_PRIMARY"])
            screen.blit(lib_txt, lib_txt.get_rect(center=req_filter_lib_rect.center))

        else:
            title_surf = font_header.render(scan_name, True, PALETTE["TEXT_PRIMARY"])
            screen.blit(title_surf, (20, 25))
            sub_surf = font_sub.render(f"Nodes Profiled: {len(nodes)}", True, PALETTE["TEXT_MUTED"])
            screen.blit(sub_surf, (20, 52))

            info_y = 80
            tips = [
                """Left-Click + Drag: 
    Move Node Target""",
                """Drag Background: 
    Box Select Nodes""",
                """Left-Click Node:
    Focus Depth Chain""",
                """Left-Click Blank Space:
    Exit Focus""",
                """Right-Click + Drag:
    Pan Workspace""",
                """Scroll Workspace:
    Structural Zoom""",
                """Hover Input + Scroll: 
    Quick Line Limit Adjust""",
                """Middle-Click Node: 
    Pin Position Lock"""
            ]
            for tip in tips:
                ts = font_node.render(tip, True, PALETTE["TEXT_INSTRUCTION"])
                screen.blit(ts, (20, info_y))
                info_y += 40

            opt_bg = PALETTE["BTN_LAYOUT_RUNNING"] if is_optimizing else PALETTE["BTN_LAYOUT_IDLE"]
            draw_button_surface(optimize_btn_rect, opt_bg, "OPTIMIZER")
            opt_fnt = get_btn_font("OPTIMIZER", font_ui, font_ui_b)
            opt_str = "END OPTIMIZER" if is_optimizing else "RUN LAYOUT OPTIMIZER"
            opt_txt = opt_fnt.render(opt_str, True, PALETTE["TEXT_PRIMARY"])
            screen.blit(opt_txt, opt_txt.get_rect(center=optimize_btn_rect.center))

            draw_button_surface(requirements_btn_rect, PALETTE["BTN_RESET_BG"], "REQUIREMENTS")
            req_fnt = get_btn_font("REQUIREMENTS", font_ui, font_ui_b)
            req_txt = req_fnt.render("REQUIREMENTS", True, PALETTE["TEXT_PRIMARY"])
            screen.blit(req_txt, req_txt.get_rect(center=requirements_btn_rect.center))

        draw_button_surface(home_btn_rect, PALETTE["BTN_RESET_BG"], "RESET_CAM")
        home_fnt = get_btn_font("RESET_CAM", font_ui, font_ui_b)
        home_txt = home_fnt.render("RESET CAM", True, PALETTE["BTN_RESET_TEXT"])
        screen.blit(home_txt, home_txt.get_rect(center=home_btn_rect.center))

        pygame.display.flip()

if __name__ == "__main__":
    test_graph = {
        "Main_Module.py": {"utils.py", "db_connector.py"},
        "utils.py": {"models.py", "logger.py"},
        "db_connector.py": {"models.py", "config.json", "Numpy"},
        "models.py": {"validators.py"},
        "logger.py": set(),
        "config.json": set(),
        "Numpy": set(),
        "validators.py": set(),
        "isolated_script.py": set(),
        "Pandas": set()
    }
    run_unified_ui(test_graph, "Dependancy Graph")