#!/usr/bin/env python3
"""
Blender 4.5 Live Bridge CLI Client (zero external dependencies).

Usage:
  python bridge/client.py ping
  python bridge/client.py scene
  python bridge/client.py exec -f scripts/01_setup_scene.py
  python bridge/client.py exec -c "import bpy; print(bpy.app.version_string)"
  python bridge/client.py capture --tag 02_hull [--fast] [--no-timelapse] [--views poster side front top]
  python bridge/client.py save [--path scene/george_shepherd_plane.blend]
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_URL = os.environ.get("BLENDER_BRIDGE_URL", "http://127.0.0.1:9876")


def _request(method: str, path: str, payload=None, base_url: str = DEFAULT_URL, timeout: float = 300.0):
    url = base_url.rstrip("/") + path
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            return err.code, json.loads(raw)
        except Exception:
            return err.code, {"ok": False, "error": raw}
    except urllib.error.URLError as err:
        return 0, {
            "ok": False,
            "error": f"Blender Live Bridge bağlantısı kurulamadı ({url}): {err.reason}. "
            "Önce start_blender_live.bat ile Blender 4.5'i başlatın.",
        }


def main():
    parser = argparse.ArgumentParser(description="Blender 4.5 Live Bridge CLI Client")
    parser.add_argument("--url", default=DEFAULT_URL, help=f"Bridge URL (default: {DEFAULT_URL})")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ping", help="Check Blender bridge health")
    sub.add_parser("scene", help="Inspect collections, objects, cameras and materials")

    p_exec = sub.add_parser("exec", help="Execute Python code or file inside live Blender")
    p_exec.add_argument("-f", "--file", help="Path to Python script (relative to project root or absolute)")
    p_exec.add_argument("-c", "--code", help="Inline Python code to execute")
    p_exec.add_argument("--no-redraw", action="store_true", help="Skip viewport redraw")

    p_cap = sub.add_parser("capture", help="Render verification views and optional 1080p timelapse frame")
    p_cap.add_argument("--tag", required=True, help="Tag prefix for renders/verify/<tag>_<view>.png")
    p_cap.add_argument("--views", nargs="+", default=["poster", "side", "front", "top"], help="Views to render")
    p_cap.add_argument("--fast", action="store_true", help="Use Workbench engine for ultra-fast silhouette capture")
    p_cap.add_argument("--no-timelapse", action="store_true", help="Skip 1080p timelapse frame")
    p_cap.add_argument("--width", type=int, default=960)
    p_cap.add_argument("--height", type=int, default=540)

    p_save = sub.add_parser("save", help="Save active .blend file")
    p_save.add_argument("--path", default="scene/george_shepherd_plane.blend", help="Target .blend path")

    args = parser.parse_args()

    if args.cmd == "ping":
        status, data = _request("GET", "/ping", base_url=args.url, timeout=15.0)
    elif args.cmd == "scene":
        status, data = _request("GET", "/scene", base_url=args.url, timeout=30.0)
    elif args.cmd == "exec":
        if not args.file and not args.code:
            parser.error("exec komutu için -f/--file veya -c/--code belirtmelisiniz.")
        payload = {"redraw": not args.no_redraw}
        if args.file:
            payload["file"] = args.file
        if args.code:
            payload["code"] = args.code
        status, data = _request("POST", "/exec", payload=payload, base_url=args.url, timeout=300.0)
    elif args.cmd == "capture":
        payload = {
            "tag": args.tag,
            "views": args.views,
            "fast": args.fast,
            "timelapse": not args.no_timelapse,
            "res": [args.width, args.height],
        }
        status, data = _request("POST", "/capture", payload=payload, base_url=args.url, timeout=600.0)
    elif args.cmd == "save":
        status, data = _request("POST", "/save", payload={"path": args.path}, base_url=args.url, timeout=60.0)
    else:
        parser.error("Bilinmeyen komut")
        return

    print(json.dumps(data, indent=2, ensure_ascii=False))
    if not data.get("ok"):
        sys.exit(1)


if __name__ == "__main__":
    main()
