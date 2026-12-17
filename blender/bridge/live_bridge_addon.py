bl_info = {
    "name": "AERTAS Blender 4.5 Live Bridge",
    "author": "Ahmet Ertas",
    "version": (1, 0, 0),
    "blender": (4, 5, 0),
    "location": "View3D > Sidebar > Live Bridge",
    "description": "Local HTTP bridge for live Python execution, viewport updates, verification captures, and timelapse frames.",
    "category": "Development",
}

import contextlib
import io
import json
import math
import os
import queue
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import bpy
from mathutils import Vector

BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = int(os.environ.get("BLENDER_BRIDGE_PORT", "9876"))

# Proje kökünü otomatik bul (bridge/ klasörünün bir üstü)
_THIS_FILE = Path(__file__).resolve()
PROJECT_DIR = _THIS_FILE.parent.parent if _THIS_FILE.parent.name == "bridge" else _THIS_FILE.parent

_TASK_QUEUE: "queue.Queue[tuple]" = queue.Queue()
_SERVER = None
_SERVER_THREAD = None
_BRIDGE_STATE = {
    "running": False,
    "commands": 0,
    "last_action": "Hazır",
    "last_error": "",
}


def _redraw_all_viewports():
    wm = bpy.context.window_manager
    if not wm:
        return
    for window in wm.windows:
        screen = window.screen
        if not screen:
            continue
        for area in screen.areas:
            if area.type in {"VIEW_3D", "OUTLINER", "PROPERTIES"}:
                area.tag_redraw()


def _get_scene_summary():
    scene = bpy.context.scene
    objects = []
    for obj in scene.objects:
        info = {
            "name": obj.name,
            "type": obj.type,
            "collection": [c.name for c in obj.users_collection],
            "location": [round(v, 3) for v in obj.location],
            "dimensions": [round(v, 3) for v in obj.dimensions],
            "visible": obj.visible_get(),
        }
        if obj.type == "MESH" and obj.data:
            info["verts"] = len(obj.data.vertices)
            info["polys"] = len(obj.data.polygons)
        objects.append(info)

    return {
        "blender_version": bpy.app.version_string,
        "filepath": bpy.data.filepath or "",
        "project_dir": str(PROJECT_DIR),
        "engine": scene.render.engine,
        "collections": [c.name for c in bpy.data.collections],
        "cameras": [o.name for o in scene.objects if o.type == "CAMERA"],
        "materials": [m.name for m in bpy.data.materials],
        "object_count": len(objects),
        "objects": objects,
    }


def _handle_exec(payload):
    code = payload.get("code")
    rel_file = payload.get("file")
    redraw = payload.get("redraw", True)

    source_name = "<bridge>"
    if rel_file:
        target = Path(rel_file)
        if not target.is_absolute():
            target = PROJECT_DIR / target
        if not target.exists():
            return {"ok": False, "error": f"Dosya bulunamadı: {target}"}
        code = target.read_text(encoding="utf-8")
        source_name = str(target)

    if not code:
        return {"ok": False, "error": "'code' veya 'file' alanı gerekli."}

    # Proje kökü ve scripts/ yolunu import edilebilir kıl
    for p in (str(PROJECT_DIR), str(PROJECT_DIR / "scripts")):
        if p not in sys.path:
            sys.path.insert(0, p)

    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    exec_globals = {
        "__name__": "__main__",
        "__file__": source_name,
        "bpy": bpy,
        "PROJECT_DIR": PROJECT_DIR,
    }

    t0 = time.time()
    try:
        compiled = compile(code, source_name, "exec")
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            exec(compiled, exec_globals)
        bpy.context.view_layer.update()
        if redraw:
            _redraw_all_viewports()
        dt = round(time.time() - t0, 3)
        _BRIDGE_STATE["commands"] += 1
        _BRIDGE_STATE["last_action"] = f"exec ({Path(source_name).name}) {dt}s"
        _BRIDGE_STATE["last_error"] = ""
        return {
            "ok": True,
            "elapsed_sec": dt,
            "stdout": stdout_buf.getvalue(),
            "stderr": stderr_buf.getvalue(),
        }
    except Exception:
        tb = traceback.format_exc()
        _BRIDGE_STATE["last_error"] = tb.splitlines()[-1] if tb else "exec error"
        return {
            "ok": False,
            "stdout": stdout_buf.getvalue(),
            "stderr": stderr_buf.getvalue(),
            "error": tb,
        }


def _look_at(obj, target_vec):
    direction = target_vec - obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()


def _create_fallback_camera(name, view_key):
    cam_data = bpy.data.cameras.new(name)
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)

    target = Vector((0.0, 0.0, 4.5))
    if view_key == "poster":
        cam_data.type = "PERSP"
        cam_data.lens = 38.0
        cam_obj.location = Vector((26.0, 34.0, 3.2))
        target = Vector((0.0, 2.0, 5.2))
    elif view_key == "side":
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 52.0
        cam_obj.location = Vector((60.0, 0.0, 6.0))
        target = Vector((0.0, 0.0, 6.0))
    elif view_key == "front":
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 62.0
        cam_obj.location = Vector((0.0, 60.0, 6.0))
        target = Vector((0.0, 0.0, 6.0))
    elif view_key == "top":
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 62.0
        cam_obj.location = Vector((0.0, 0.0, 65.0))
        target = Vector((0.0, 0.0, 0.0))
    else:
        cam_data.type = "PERSP"
        cam_data.lens = 45.0
        cam_obj.location = Vector((35.0, 35.0, 20.0))

    cam_data.clip_start = 0.2
    cam_data.clip_end = 500.0
    _look_at(cam_obj, target)
    return cam_obj


def _next_timelapse_path(tl_dir: Path) -> Path:
    tl_dir.mkdir(parents=True, exist_ok=True)
    max_idx = 0
    for p in tl_dir.glob("frame_*.png"):
        m = re.match(r"frame_(\d+)\.png$", p.name)
        if m:
            max_idx = max(max_idx, int(m.group(1)))
    return tl_dir / f"frame_{max_idx + 1:04d}.png"


def _handle_capture(payload):
    tag = re.sub(r"[^a-zA-Z0-9_\-]", "_", str(payload.get("tag", "check")))
    views = payload.get("views") or ["poster", "side", "front", "top"]
    fast = bool(payload.get("fast", False))
    timelapse = bool(payload.get("timelapse", True))
    res = payload.get("res") or [960, 540]
    tl_res = payload.get("timelapse_res") or [1920, 1080]

    scene = bpy.context.scene
    render = scene.render

    # Mevcut render ayarlarını yedekle
    orig_engine = render.engine
    orig_cam = scene.camera
    orig_x = render.resolution_x
    orig_y = render.resolution_y
    orig_pct = render.resolution_percentage
    orig_path = render.filepath
    orig_fmt = render.image_settings.file_format
    orig_samples = getattr(scene.eevee, "taa_render_samples", 64) if hasattr(scene, "eevee") else 64

    verify_dir = PROJECT_DIR / "renders" / "verify"
    verify_dir.mkdir(parents=True, exist_ok=True)
    tl_dir = PROJECT_DIR / "renders" / "timelapse"

    cam_map = {
        "poster": "Cam_Poster",
        "side": "Cam_Side",
        "front": "Cam_Front",
        "top": "Cam_Top",
    }
    temp_cams = []
    saved_files = {}

    t0 = time.time()
    try:
        render.image_settings.file_format = "PNG"
        render.resolution_percentage = 100
        if fast:
            render.engine = "BLENDER_WORKBENCH"
        else:
            render.engine = "BLENDER_EEVEE_NEXT"
            if hasattr(scene, "eevee"):
                scene.eevee.taa_render_samples = 16

        render.resolution_x = int(res[0])
        render.resolution_y = int(res[1])

        for v in views:
            v_key = str(v).lower()
            cam_name = cam_map.get(v_key, v)
            cam_obj = bpy.data.objects.get(cam_name)
            if cam_obj is None or cam_obj.type != "CAMERA":
                cam_obj = _create_fallback_camera(f"_TmpBridgeCam_{v_key}", v_key)
                temp_cams.append(cam_obj)

            scene.camera = cam_obj
            out_path = verify_dir / f"{tag}_{v_key}.png"
            render.filepath = str(out_path)
            bpy.ops.render.render(write_still=True)
            saved_files[v_key] = str(out_path)

        # Sabit poster kamerasından otomatik 1080p time-lapse karesi
        tl_path_str = None
        if timelapse:
            poster_cam = bpy.data.objects.get("Cam_Poster")
            if poster_cam is None or poster_cam.type != "CAMERA":
                poster_cam = _create_fallback_camera("_TmpBridgeCam_tl", "poster")
                temp_cams.append(poster_cam)
            scene.camera = poster_cam
            render.engine = "BLENDER_EEVEE_NEXT"
            if hasattr(scene, "eevee"):
                scene.eevee.taa_render_samples = 24
            render.resolution_x = int(tl_res[0])
            render.resolution_y = int(tl_res[1])
            tl_path = _next_timelapse_path(tl_dir)
            render.filepath = str(tl_path)
            bpy.ops.render.render(write_still=True)
            tl_path_str = str(tl_path)

        dt = round(time.time() - t0, 2)
        _BRIDGE_STATE["commands"] += 1
        _BRIDGE_STATE["last_action"] = f"capture ({tag}) {dt}s"
        _BRIDGE_STATE["last_error"] = ""
        return {
            "ok": True,
            "elapsed_sec": dt,
            "verify": saved_files,
            "timelapse": tl_path_str,
        }
    except Exception:
        tb = traceback.format_exc()
        _BRIDGE_STATE["last_error"] = tb.splitlines()[-1] if tb else "capture error"
        return {"ok": False, "error": tb}
    finally:
        # Geçici kameraları sil ve ayarları eski haline döndür
        for tmp in temp_cams:
            data = tmp.data
            bpy.data.objects.remove(tmp, do_unlink=True)
            if data and data.users == 0:
                bpy.data.cameras.remove(data)
        render.engine = orig_engine
        scene.camera = orig_cam
        render.resolution_x = orig_x
        render.resolution_y = orig_y
        render.resolution_percentage = orig_pct
        render.filepath = orig_path
        render.image_settings.file_format = orig_fmt
        if hasattr(scene, "eevee"):
            scene.eevee.taa_render_samples = orig_samples
        _redraw_all_viewports()


def _handle_save(payload):
    rel_path = payload.get("path") or "scene/george_shepherd_plane.blend"
    target = Path(rel_path)
    if not target.is_absolute():
        target = PROJECT_DIR / target
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        bpy.ops.wm.save_as_mainfile(filepath=str(target))
        _BRIDGE_STATE["commands"] += 1
        _BRIDGE_STATE["last_action"] = f"save ({target.name})"
        _BRIDGE_STATE["last_error"] = ""
        return {"ok": True, "filepath": str(target)}
    except Exception:
        tb = traceback.format_exc()
        _BRIDGE_STATE["last_error"] = tb.splitlines()[-1] if tb else "save error"
        return {"ok": False, "error": tb}


def _dispatch_on_main_thread(fn, payload, timeout=300.0):
    done = threading.Event()
    holder = {}
    _TASK_QUEUE.put((fn, payload, holder, done))
    if not done.wait(timeout=timeout):
        return {"ok": False, "error": f"Blender ana thread zaman aşımı ({timeout}s)"}
    return holder.get("result", {"ok": False, "error": "Boş yanıt"})


def _process_queue():
    while not _TASK_QUEUE.empty():
        try:
            fn, payload, holder, done = _TASK_QUEUE.get_nowait()
        except queue.Empty:
            break
        try:
            holder["result"] = fn(payload)
        except Exception:
            holder["result"] = {"ok": False, "error": traceback.format_exc()}
        finally:
            done.set()
    return 0.05 if _BRIDGE_STATE["running"] else None


class _BridgeHTTPHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Konsolu kirletme
        pass

    def _send_json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        if self.path == "/ping":
            res = _dispatch_on_main_thread(
                lambda _: {
                    "ok": True,
                    "blender_version": bpy.app.version_string,
                    "project_dir": str(PROJECT_DIR),
                    "filepath": bpy.data.filepath or "",
                    "commands": _BRIDGE_STATE["commands"],
                    "last_action": _BRIDGE_STATE["last_action"],
                },
                {},
                timeout=15.0,
            )
            self._send_json(200, res)
        elif self.path == "/scene":
            res = _dispatch_on_main_thread(lambda _: {"ok": True, "scene": _get_scene_summary()}, {}, timeout=30.0)
            self._send_json(200, res)
        else:
            self._send_json(404, {"ok": False, "error": f"Bilinmeyen GET yolu: {self.path}"})

    def do_POST(self):
        try:
            payload = self._read_json()
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": f"Geçersiz JSON: {exc}"})
            return

        if self.path == "/exec":
            res = _dispatch_on_main_thread(_handle_exec, payload, timeout=300.0)
            self._send_json(200 if res.get("ok") else 500, res)
        elif self.path == "/capture":
            res = _dispatch_on_main_thread(_handle_capture, payload, timeout=600.0)
            self._send_json(200 if res.get("ok") else 500, res)
        elif self.path == "/save":
            res = _dispatch_on_main_thread(_handle_save, payload, timeout=60.0)
            self._send_json(200 if res.get("ok") else 500, res)
        else:
            self._send_json(404, {"ok": False, "error": f"Bilinmeyen POST yolu: {self.path}"})


def start_server():
    global _SERVER, _SERVER_THREAD
    if _BRIDGE_STATE["running"]:
        return
    ThreadingHTTPServer.allow_reuse_address = True
    _SERVER = ThreadingHTTPServer((BRIDGE_HOST, BRIDGE_PORT), _BridgeHTTPHandler)
    _BRIDGE_STATE["running"] = True
    _BRIDGE_STATE["last_action"] = f"Dinleniyor ({BRIDGE_HOST}:{BRIDGE_PORT})"
    _BRIDGE_STATE["last_error"] = ""

    _SERVER_THREAD = threading.Thread(target=_SERVER.serve_forever, daemon=True)
    _SERVER_THREAD.start()

    if not bpy.app.timers.is_registered(_process_queue):
        bpy.app.timers.register(_process_queue, first_interval=0.05, persistent=True)

    print(f"[LiveBridge] Aktif -> http://{BRIDGE_HOST}:{BRIDGE_PORT} | Proje: {PROJECT_DIR}")


def stop_server():
    global _SERVER, _SERVER_THREAD
    _BRIDGE_STATE["running"] = False
    if _SERVER is not None:
        try:
            _SERVER.shutdown()
            _SERVER.server_close()
        except Exception:
            pass
        _SERVER = None
    _SERVER_THREAD = None
    _BRIDGE_STATE["last_action"] = "Durduruldu"
    print("[LiveBridge] Durduruldu.")


class LIVEBRIDGE_OT_start(bpy.types.Operator):
    bl_idname = "livebridge.start"
    bl_label = "Köprüyü Başlat"

    def execute(self, context):
        start_server()
        return {"FINISHED"}


class LIVEBRIDGE_OT_stop(bpy.types.Operator):
    bl_idname = "livebridge.stop"
    bl_label = "Köprüyü Durdur"

    def execute(self, context):
        stop_server()
        return {"FINISHED"}


class LIVEBRIDGE_PT_panel(bpy.types.Panel):
    bl_label = "Live Bridge"
    bl_idname = "LIVEBRIDGE_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Live Bridge"

    def draw(self, context):
        layout = self.layout
        box = layout.box()
        status = "AKTİF" if _BRIDGE_STATE["running"] else "KAPALI"
        box.label(text=f"Durum: {status} (:{BRIDGE_PORT})")
        box.label(text=f"Komut: {_BRIDGE_STATE['commands']}")
        box.label(text=f"Son: {_BRIDGE_STATE['last_action']}")
        if _BRIDGE_STATE["last_error"]:
            box.label(text=f"Hata: {_BRIDGE_STATE['last_error'][:40]}", icon="ERROR")

        row = layout.row()
        if _BRIDGE_STATE["running"]:
            row.operator("livebridge.stop", icon="PAUSE")
        else:
            row.operator("livebridge.start", icon="PLAY")


_CLASSES = (LIVEBRIDGE_OT_start, LIVEBRIDGE_OT_stop, LIVEBRIDGE_PT_panel)


def register():
    for cls in _CLASSES:
        try:
            bpy.utils.register_class(cls)
        except ValueError:
            pass
    start_server()


def unregister():
    stop_server()
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except ValueError:
            pass


if __name__ == "__main__":
    register()
