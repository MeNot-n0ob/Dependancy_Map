import os
import time
from pathlib import Path
import json
import re
import tkinter as tk
from tkinter import filedialog

script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)

DEPENDENCY_PATTERNS = {
    r'\.py$|\.ipynb$': [
        r'^\s*import\s+([a-zA-Z0-9_\.]+)',
        r'^\s*from\s+([a-zA-Z0-9_\.]+)\s+import'
    ],
    r'\.js$|\.jsx$|\.ts$|\.tsx$': [
        r'require\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)',
        r'import\s+.*?from\s+[\'"]([^\'"]+)[\'"]',
        r'import\s+[\'"]([^\'"]+)[\'"]'
    ],
    r'\.c$|\.cpp$|\.h$|\.hpp$|\.cc$': [
        r'^\s*#include\s+[\'<]([^\'>]+)[\'>]'
    ],
    r'\.cs$|\.java$': [
        r'^\s*using\s+([a-zA-Z0-9_\.]+)\s*;',
        r'^\s*import\s+([a-zA-Z0-9_\.]+)\s*;'
    ],
    r'\.php$': [
        r'require\s*[\'"]([^\'"]+)[\'"]',
        r'require_once\s*[\'"]([^\'"]+)[\'"]',
        r'include\s*[\'"]([^\'"]+)[\'"]',
        r'include_once\s*[\'"]([^\'"]+)[\'"]',
        r'use\s+([a-zA-Z0-9_\\]+)'
    ],
    r'\.go$': [
        r'^\s*import\s+[\'"]([^\'"]+)[\'"]',
        r'^\s*[\'"]([^\'"]+)[\'"]\s*$'
    ],
    r'\.rb$': [
        r'^\s*require\s+[\'"]([^\'"]+)[\'"]',
        r'^\s*require_relative\s+[\'"]([^\'"]+)[\'"]'
    ],
    r'\.rs$': [
        r'^\s*use\s+([a-zA-Z0-9_:]+)'
    ],
    r'\.r$|\.rmd$': [
        r'library\s*\(\s*([a-zA-Z0-9_\.]+)\s*\)',
        r'require\s*\(\s*([a-zA-Z0-9_\.]+)\s*\)'
    ],
    r'\.kt$|\.swift$': [
        r'^\s*import\s+([a-zA-Z0-9_\.]+)'
    ],
    r'\.dart$': [
        r'^\s*import\s+[\'"]([^\'"]+)[\'"]'
    ],
    r'\.scala$': [
        r'^\s*import\s+([a-zA-Z0-9_\.\{\}]+)'
    ],
    r'\.sql$': [
        r'@@\s*([a-zA-Z0-9_\.\-\/]+)',
        r'^\s*START\s+([a-zA-Z0-9_\.\-\/]+)'
    ],
    r'\.vb$|\.vbs$': [
        r'^\s*Imports\s+([a-zA-Z0-9_\.]+)',
        r'CreateObject\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)'
    ],
    r'\.bat$|\.cmd$': [
        r'^\s*call\s+([a-zA-Z0-9_\.\-\\\s]+)',
        r'^\s*start\s+([a-zA-Z0-9_\.\-\\\s]+)'
    ],
    r'\.sh$': [
        r'^\s*source\s+([a-zA-Z0-9_\.\-\/]+)',
        r'^\s*\.\s+([a-zA-Z0-9_\.\-\/]+)'
    ]
}

def clean_source_code(raw_content, ext):
    if ext in ['.js', '.jsx', '.ts', '.tsx', '.c', '.cpp', '.h', '.hpp', '.cc', '.cs', '.java', '.php', '.go', '.rs', '.swift', '.scala', '.sql']:
        raw_content = re.sub(r'/\*.*?\*/', '', raw_content, flags=re.DOTALL)
        
    if ext in ['.py', '.ipynb']:
        raw_content = re.sub(r"'''.*?'''", '', raw_content, flags=re.DOTALL)
        raw_content = re.sub(r'""".*?"""', '', raw_content, flags=re.DOTALL)

    lines = raw_content.splitlines()
    cleaned_lines = []

    for line in lines:
        if ext in ['.py', '.ipynb', '.rb', '.r', '.rmd', '.sh']:
            line = line.split('#')[0]
        elif ext in ['.js', '.jsx', '.ts', '.tsx', '.c', '.cpp', '.h', '.hpp', '.cc', '.cs', '.java', '.php', '.go', '.rs', '.kt', '.swift', '.scala']:
            line = line.split('//')[0]
        elif ext in ['.sql']:
            line = line.split('--')[0]
        elif ext in ['.vb', '.vbs']:
            line = line.split("'")[0]
        elif ext in ['.bat', '.cmd']:
            if line.strip().lower().startswith('rem '): 
                continue
        cleaned_lines.append(line)

    return cleaned_lines

def clean_dependency_name(match_str, file_ext):
    ext = file_ext.lower()
    match_str = match_str.strip()
    
    if ext in ['.py', '.ipynb', '.java', '.cs', '.kt', '.swift', '.vb', '.scala']:
        match_str = match_str.replace('.', '/')
    elif ext in ['.php', '.rs']:
        match_str = match_str.replace('\\', '/').replace('::', '/')
        
    return match_str

def extract_dependencies(file_path):
    path = Path(file_path)
    ext = path.suffix.lower()
    
    active_patterns = []
    for ext_pattern, regex_list in DEPENDENCY_PATTERNS.items():
        if re.search(ext_pattern, ext):
            active_patterns = regex_list
            break
            
    if not active_patterns:
        return []

    try:
        if ext == '.ipynb':
            raw_code_blocks = []
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                notebook = json.load(f)
                for cell in notebook.get('cells', []):
                    if cell.get('cell_type') == 'code':
                        raw_code_blocks.append("".join(cell.get('source', [])))
            cleaned_lines = clean_source_code("\n".join(raw_code_blocks), ext)
        else:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                cleaned_lines = clean_source_code(f.read(), ext)
    except Exception:
        return []

    dependencies = []
    for line in cleaned_lines:
        for pattern in active_patterns:
            matches = re.findall(pattern, line.strip())
            for match in matches:
                cleaned = clean_dependency_name(match, ext)
                if cleaned and cleaned.lower() != "null" and not cleaned.startswith(('"', "'")):
                    dependencies.append(cleaned)
                    
    return list(set(dependencies))

def get_all_files(root_path, timeout=2.0):
    files_list = []
    start_time = time.time()
    
    for dirpath, _, filenames in os.walk(root_path, onerror=lambda e: None):
        if time.time() - start_time > timeout:
            print("Scan timeout reached. Folders are nested too deep.")
            break
        for filename in filenames:
            files_list.append(Path(dirpath) / filename)
    return files_list

root = tk.Tk()
root.wm_attributes('-topmost', True)
root.withdraw()

root_input = filedialog.askdirectory(title="Select a folder to begin search")

root.quit()
root.destroy()

if not root_input:
    print("No folder selected. Exiting.")
    exit()

Root = Path(root_input).resolve()
all_files = get_all_files(Root)

local_lookup = {}
for f in all_files:
    try:
        rel_path = f.resolve().relative_to(Root)
        rel_str = rel_path.as_posix()
        rel_no_ext = rel_path.with_suffix('').as_posix()
        
        local_lookup[rel_str] = rel_path.name
        local_lookup[rel_no_ext] = rel_path.name
        local_lookup[rel_path.name] = rel_path.name
        local_lookup[rel_path.with_suffix('').name] = rel_path.name
    except ValueError:
        continue

graph = {}

for file_path in all_files:
    try:
        source_rel = file_path.resolve().relative_to(Root)
        source_node = source_rel.name
    except ValueError:
        source_node = file_path.name

    if source_node not in graph:
        graph[source_node] = set()
        
    deps = extract_dependencies(file_path)
    for dep in deps:
        resolved_name = local_lookup.get(dep)
        if not resolved_name:
            try:
                absolute_dep = (file_path.parent / dep).resolve()
                rel_to_root = absolute_dep.relative_to(Root).as_posix()
                resolved_name = local_lookup.get(rel_to_root) or local_lookup.get(absolute_dep.with_suffix('').relative_to(Root).as_posix())
            except Exception:
                pass

        if not resolved_name:
            resolved_name = Path(dep).name

        graph[source_node].add(resolved_name)
        if resolved_name not in graph:
            graph[resolved_name] = set()

graph = {k: list(v) for k, v in graph.items() if v or any(k in targets for targets in graph.values())}

from Map import run_unified_ui
run_unified_ui(graph, scan_name="Keyword Scan")