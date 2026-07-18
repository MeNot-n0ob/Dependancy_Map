import os
import sys
import time
from pathlib import Path
import subprocess
import re
from tkinter import filedialog, Tk

script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)

def get_surface_imports(file_path):
    imports = set()
    try:
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            for line in f:
                line = line.strip()
                if line.startswith('#') or not line:
                    continue
                match1 = re.match(r'^\s*import\s+([a-zA-Z0-9_\.]+)', line)
                if match1:
                    imports.add(match1.group(1).split('.')[0])
                match2 = re.match(r'^\s*from\s+([a-zA-Z0-9_\.]+)', line)
                if match2:
                    imports.add(match2.group(1).split('.')[0])
    except Exception:
        pass
    return imports

def get_runtime_dependencies_silent(file_path, surface_packages, timeout=1.0):
    escaped_parent = str(file_path.parent).replace('\\', '\\\\')
    escaped_file = str(file_path).replace('\\', '\\\\')
    
    payload = f"""
import sys
import os
from pathlib import Path

saved_stdout = os.dup(1)
saved_stderr = os.dup(2)

null_fds = [os.open(os.devnull, os.O_WRONLY) for _ in range(2)]
os.dup2(null_fds[0], 1)
os.dup2(null_fds[1], 2)

sys.modules['tkinter'] = type('mock', (object,), {{'Tk': lambda *a,**k: type('tk', (object,), {{'withdraw': lambda *a:None, 'mainloop': lambda *a:None}})()}})

try:
    import pygame
    def mock_set_mode(*args, **kwargs):
        return pygame.Surface(args[0] if args else (100, 100))
    pygame.display.set_mode = mock_set_mode
    pygame.init = lambda: None
except Exception:
    pass

try:
    sys.path.insert(0, os.path.abspath(r"{escaped_parent}"))
    import importlib.util
    spec = importlib.util.spec_from_file_location("__main_target__", r"{escaped_file}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["__main_target__"] = module
    spec.loader.exec_module(module)
except Exception:
    pass
finally:
    os.dup2(saved_stdout, 1)
    os.dup2(saved_stderr, 2)
    os.close(saved_stdout)
    os.close(saved_stderr)
    os.close(null_fds[0])
    os.close(null_fds[1])
    
    sys.stdout = sys.__stdout__
    sys.stderr = sys.__stderr__
    
    local_dir = os.path.abspath(r"{escaped_parent}")
    global_roots = set()
    local_files = set()

    for mod_name, mod in list(sys.modules.items()):
        if mod_name in ("__main_target__", "__main__") or not mod:
            continue
        
        root_name = mod_name.split('.')[0]
        if root_name.startswith('_'):
            continue

        if hasattr(mod, '__file__') and mod.__file__:
            mod_path = os.path.abspath(mod.__file__)
            if mod_path.startswith(local_dir):
                local_files.add(Path(mod_path).name)
            else:
                global_roots.add(root_name)
        else:
            global_roots.add(root_name)

    for local_file in local_files:
        print(f"local:{{local_file}}")
    for global_pkg in global_roots:
        print(f"global:{{global_pkg}}")
"""
    
    env = os.environ.copy()
    env["SDL_VIDEODRIVER"] = "dummy"
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["MPLBACKEND"] = "Template"

    try:
        result = subprocess.run(
            [sys.executable, "-c", payload],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env
        )
        
        resolved_deps = set()
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.startswith("local:"):
                resolved_deps.add(line.replace("local:", ""))
            elif line.startswith("global:"):
                pkg = line.replace("global:", "")
                if pkg not in ('sys', 'os', 'builtins', 'encodings', 'importlib', 'subprocess', 'time', 'pathlib'):
                    if pkg in surface_packages:
                        resolved_deps.add(pkg)
                    
        return list(resolved_deps)
        
    except subprocess.TimeoutExpired:
        return []
    except Exception:
        return []

def get_all_files(root_path, timeout=2.0):
    files_list = []
    start_time = time.time()
    for dirpath, _, filenames in os.walk(root_path, onerror=lambda e: None):
        if time.time() - start_time > timeout:
            break
        for filename in filenames:
            if filename.endswith(('.py', '.ipynb')):
                files_list.append(Path(dirpath) / filename)
    return files_list

root_win = Tk()
root_win.withdraw()

root_input = filedialog.askdirectory(title="Select Source Folder for Runtime Scan")

root_win.destroy()

if not root_input:
    print("Scan cancelled: No folder selected.")
    sys.exit()

root = Path(root_input).resolve()
all_files = get_all_files(root)

local_filenames = {f.name for f in all_files}
graph = {}

for file_path in all_files:
    source_node = file_path.name
    if source_node not in graph:
        graph[source_node] = set()
        
    surface_packages = get_surface_imports(file_path)
    deps = get_runtime_dependencies_silent(file_path, surface_packages, timeout=1.0)
    for dep in deps:
        if dep != source_node:
            graph[source_node].add(dep)
            if dep not in graph:
                graph[dep] = set()

graph = {k: list(v) for k, v in graph.items() if v or any(k in targets for targets in graph.values())}

from Map import run_unified_ui
run_unified_ui(graph, scan_name="OS Runtime Scan")