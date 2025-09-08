#!/usr/bin/env python3
# img2cabinet_lsp.py
# Usage:
#   pip install anthropic python-dotenv pillow
#   setx ANTHROPIC_API_KEY "sk-ant-..."   # Windows (or export on Mac/Linux)
#   python img2cabinet_lsp.py input.jpg -o GENERATE3DCABINET_from_image.lsp

import argparse
import base64
import io
import json
import os
from typing import Any, Dict, Tuple

from dotenv import load_dotenv
from PIL import Image
import anthropic

# ---------------- Config ----------------
MODEL_NAME = "claude-3-7-sonnet-latest"
MAX_TOKENS = 4000
TEMPERATURE = 0.2
# ----------------------------------------

SCHEMA_PROMPT = """You are a CAD vision-to-code expert.
Given a single cabinet elevation image, infer a structured plan for a 3D cabinet.

RULES:
- Return ONLY JSON. No prose, no code fences, no commentary.
- Units: millimetres. Origin (x=0,y=0,z=0) at left-front-bottom.
  +x: right (width), +y: toward back (depth), +z: up.
- Default thickness=18, depth=600 if unknown.
- Doors/drawers: provide front bounding boxes at face (y≈0..20). Drawers have state {"open"|"closed"} and "open_pull" (mm toward -Y when open).
- Use these drawer layer names if colors are implied: RED-DRAWERS, BLUE-DRAWERS, GREEN-DRAWERS, CYAN-DRAWERS, MAGENTA-DRAWERS, YELLOW-DRAWERS, ORANGE-AREAS, YELLOW-AREAS, VIOLET-AREAS, DARK-BLUE.
- Add visible vertical/horizontal divider plates.

JSON SCHEMA (example structure, values may differ):
{
  "units": "mm",
  "thickness": 18.0,
  "height": 2100.0,
  "depth": 600.0,
  "cabinets": [
    {
      "x": 0.0,
      "width": 1600.0,
      "height": 2100.0,
      "depth": 600.0,
      "dividers": [
        {"type":"vertical","x0":800.0,"z0":0.0,"z1":2100.0,"thickness":18.0},
        {"type":"horizontal","z0":700.0,"x0":0.0,"x1":1600.0,"thickness":18.0}
      ],
      "drawers": [
        {"x":818.0,"y_front":0.0,"z":18.0,"width":764.0,"height":525.0,"depth":600.0,"state":"closed","open_pull":0,"layer":"RED-DRAWERS"},
        {"x":818.0,"y_front":0.0,"z":1068.0,"width":764.0,"height":525.0,"depth":600.0,"state":"open","open_pull":150,"layer":"BLUE-DRAWERS"}
      ],
      "doors": [
        {"x":0.0,"y_front":0.0,"z":1068.0,"width":782.0,"height":1032.0,"thickness":20.0,"state":"closed","hinge":"right"}
      ]
    }
  ]
}
Return ONLY JSON.
"""

# --------- Utilities: image + JSON extraction ---------
def image_to_base64_png(path: str) -> Tuple[str, str]:
    with Image.open(path) as im:
        im = im.convert("RGBA") if im.mode in ("P", "LA") else im.convert("RGB")
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        data = base64.b64encode(buf.getvalue()).decode("utf-8")
    return data, "image/png"

def extract_json(text: str) -> Dict[str, Any]:
    """Robustly extract JSON from Claude responses that may include fences or extra text."""
    t = text.strip()

    # 1) Code fence unwrap
    if t.startswith("```"):
        parts = t.split("```")
        # try each fenced block that isn't a language tag
        for p in parts:
            p = p.strip()
            if not p or p.lower().startswith(("json", "javascript")):
                continue
            try:
                return json.loads(p)
            except Exception:
                pass  # try next strategy

    # 2) Find first balanced {...}
    start = t.find("{")
    end = t.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = t[start:end + 1]
        # try direct
        try:
            return json.loads(candidate)
        except Exception:
            # try to balance braces by scanning
            stack = 0
            for i, ch in enumerate(t[start:], start):
                if ch == "{":
                    stack += 1
                elif ch == "}":
                    stack -= 1
                    if stack == 0:
                        try:
                            return json.loads(t[start:i + 1])
                        except Exception:
                            break

    # 3) Give up: raise with helpful snippet
    raise ValueError("Could not parse JSON from Claude response.\n--- RAW START ---\n"
                     f"{t[:1200]}\n--- RAW END ---")

# ---------------- Anthropic call ----------------
def call_claude(image_b64: str, media_type: str, api_key: str, debug: bool=False) -> Dict[str, Any]:
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(
        model=MODEL_NAME,
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
        system="Return ONLY valid JSON. No code fences. No extra text.",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": SCHEMA_PROMPT},
                {"type": "image",
                 "source": {"type": "base64", "media_type": media_type, "data": image_b64}}
            ],
        }],
    )
    raw = "".join([blk.text for blk in msg.content if getattr(blk, "text", None)])
    if debug:
        with open("claude_raw_reply.txt", "w", encoding="utf-8") as f:
            f.write(raw or "")
        print("🔎 Saved Claude raw reply to claude_raw_reply.txt")
    return extract_json(raw or "")

# ----------------- LISP GENERATOR -----------------

# 1) Global compatibility patch: override any old foreach-based ensure-layers
COMPAT_PATCH = r"""
(vl-load-com)
;;; Compat: override any old ensure-layers that used FOREACH (causes 'incorrect object to bind: T')
(defun ensure-layer (name color /)
  (if (tblsearch "LAYER" name)
    (vl-cmdf "_.-LAYER" "_S" name "")
    (progn (vl-cmdf "_.-LAYER" "_M" name "_C" (itoa color) name "") (vl-cmdf "_.-LAYER" ""))
  )
  name
)
(defun ensure-layers (lst / a)
  (while lst (setq a (car lst)) (apply 'ensure-layer a) (setq lst (cdr lst)))
)
"""

# 2) Namespaced helpers used by our new command
LISP_HELPERS = r"""
;;; ---------- Safe, namespaced helpers ----------
(defun g3c-ensure-layer (name color /)
  (if (tblsearch "LAYER" name)
    (vl-cmdf "_.-LAYER" "_S" name "")
    (progn (vl-cmdf "_.-LAYER" "_M" name "_C" (itoa color) name "") (vl-cmdf "_.-LAYER" ""))
  )
  name
)
(defun g3c-ensure-layers (lst / a)
  (while lst (setq a (car lst)) (apply 'g3c-ensure-layer a) (setq lst (cdr lst)))
)
(defun g3c-create-all-layers ( / )
  (g3c-ensure-layers
    '(
      ("CABINET-FRAME" 7) ("CABINET-PANELS" 7)
      ("RED-DRAWERS" 1) ("BLUE-DRAWERS" 5) ("GREEN-DRAWERS" 3)
      ("CYAN-DRAWERS" 4) ("MAGENTA-DRAWERS" 6) ("YELLOW-DRAWERS" 2)
      ("DOORS-CLOSED" 8) ("DOORS-OPEN" 6) ("HANDLES" 7) ("HINGES" 9)
      ("ORANGE-AREAS" 30) ("YELLOW-AREAS" 2) ("VIOLET-AREAS" 200) ("DARK-BLUE" 5)
    )
  )
)
(defun g3c-create-cabinet-frame (x y z width height depth / t)
  (setq t 18.0)
  (command "_.layer" "_set" "CABINET-FRAME" "")
  (command "_.box" (list x y z) (list (+ x width) (+ y depth) (+ z t)))
  (command "_.box" (list x y (- (+ z height) t)) (list (+ x width) (+ y depth) (+ z height)))
  (command "_.box" (list x y z) (list (+ x t) (+ y depth) (+ z height)))
  (command "_.box" (list (- (+ x width) t) y z) (list (+ x width) (+ y depth) (+ z height)))
  (command "_.box" (list x (- (+ y depth) t) z) (list (+ x width) (+ y depth) (+ z height)))
)
(defun g3c-create-vertical-divider (x0 y0 z0 z1 th /)
  (command "_.layer" "_set" "CABINET-PANELS" "")
  (command "_.box" (list x0 y0 z0) (list (+ x0 th) (+ y0 582.0) z1))
)
(defun g3c-create-horizontal-divider (x0 x1 y0 z0 th /)
  (command "_.layer" "_set" "CABINET-PANELS" "")
  (command "_.box" (list x0 y0 z0) (list x1 (+ y0 564.0) (+ z0 th)))
)
(defun g3c-create-closed-drawer (x y z width depth height /)
  (command "_.box" (list (+ x 5.0) y (+ z 5.0)) (list (+ x width -5.0) (+ y 20.0) (+ z height -5.0)))
  (command "_.box" (list (+ x 10.0) (+ y 20.0) (+ z 10.0)) (list (+ x width -10.0) (+ y depth -30.0) (+ z height -10.0)))
  (command "_.layer" "_set" "HANDLES" "")
  (command "_.box" (list (+ x (/ width 2.0) -20.0) (- y 5.0) (+ z (/ height 2.0) -3.0))
                  (list (+ x (/ width 2.0)  20.0) y (+ z (/ height 2.0)  3.0)))
)
(defun g3c-create-open-drawer (x y z width depth height pull /)
  (command "_.box" (list (+ x 5.0) (- y pull) (+ z 5.0))
                  (list (+ x width -5.0) (- y pull -20.0) (+ z height -5.0)))
  (command "_.box" (list (+ x 10.0) (- y pull -20.0) (+ z 10.0))
                  (list (+ x width -10.0) (+ y 20.0) (+ z height -10.0)))
  (command "_.layer" "_set" "HANDLES" "")
  (command "_.box" (list (+ x (/ width 2.0) -20.0) (- y pull -25.0) (+ z (/ height 2.0) -3.0))
                  (list (+ x (/ width 2.0)  20.0) (- y pull -23.0) (+ z (/ height 2.0)  3.0)))
)
(defun g3c-create-cabinet-door (x y z width thick height openp /)
  (if openp
    (command "_.box" (list (- x thick) (+ y 50.0) (+ z 5.0)) (list x (+ y 50.0) (+ z height -5.0)))
    (command "_.box" (list (+ x 5.0) y (+ z 5.0)) (list (+ x width -5.0) (+ y thick) (+ z height -5.0)))
  )
  (command "_.layer" "_set" "HANDLES" "")
  (if openp
    (command "_.box" (list (- x thick -2.0) (+ y 20.0) (+ z (/ height 2.0) -5.0))
                     (list (- x thick -4.0) (+ y 22.0) (+ z (/ height 2.0)  5.0)))
    (command "_.box" (list (+ x width -40.0) (- y 5.0) (+ z (/ height 2.0) -5.0))
                     (list (+ x width -38.0) y (+ z (/ height 2.0)  5.0)))
  )
)
(defun g3c-setup-3d-view ( / )
  (command "_.view" "_swiso")
  (command "_.zoom" "_extents")
  (command "_.vscurrent" "_realistic")
  (command "_.regen")
)
(defun C:TOPVIEW () (command "_.view" "_top") (command "_.zoom" "_extents") (princ))
(defun C:FRONTVIEW () (command "_.view" "_front") (command "_.zoom" "_extents") (princ))
(defun C:SIDEVIEW () (command "_.view" "_right") (command "_.zoom" "_extents") (princ))
(defun C:ISOVIEW () (command "_.view" "_swiso") (command "_.zoom" "_extents") (princ))
"""

def lisp_escape_num(v: float) -> str:
    return f"{float(v):.4f}".rstrip('0').rstrip('.') if isinstance(v, (int, float)) else str(v)

def emit_drawer(d: Dict[str, Any]) -> str:
    x = lisp_escape_num(d["x"])
    y = lisp_escape_num(d.get("y_front", 0.0))
    z = lisp_escape_num(d["z"])
    w = lisp_escape_num(d["width"])
    h = lisp_escape_num(d["height"])
    depth = lisp_escape_num(d.get("depth", 600.0))
    layer = d.get("layer", "RED-DRAWERS")
    if d.get("state", "closed").lower() == "open":
        pull = lisp_escape_num(max(0.0, float(d.get("open_pull", 150.0))))
        call = f'(g3c-create-open-drawer {x} {y} {z} {w} {depth} {h} {pull})'
    else:
        call = f'(g3c-create-closed-drawer {x} {y} {z} {w} {depth} {h})'
    return f'  (command "_.layer" "_set" "{layer}" "")\n  {call}\n'

def emit_divider(v: Dict[str, Any]) -> str:
    th = lisp_escape_num(v.get("thickness", 18.0))
    if v.get("type", "vertical") == "horizontal":
        x0 = lisp_escape_num(v["x0"]); x1 = lisp_escape_num(v["x1"])
        y0 = lisp_escape_num(v.get("y0", 18.0)); z0 = lisp_escape_num(v["z0"])
        return f'  (g3c-create-horizontal-divider {x0} {x1} {y0} {z0} {th})\n'
    else:
        x0 = lisp_escape_num(v["x0"]); y0 = lisp_escape_num(v.get("y0", 18.0))
        z0 = lisp_escape_num(v["z0"]); z1 = lisp_escape_num(v["z1"])
        return f'  (g3c-create-vertical-divider {x0} {y0} {z0} {z1} {th})\n'

def emit_door(d: Dict[str, Any]) -> str:
    x = lisp_escape_num(d["x"])
    y = lisp_escape_num(d.get("y_front", 0.0))
    z = lisp_escape_num(d["z"])
    w = lisp_escape_num(d["width"])
    h = lisp_escape_num(d["height"])
    thick = lisp_escape_num(d.get("thickness", 20.0))
    is_open = "T" if d.get("state", "closed").lower() == "open" else "nil"
    layer = "DOORS-OPEN" if is_open == "T" else "DOORS-CLOSED"
    return f'  (command "_.layer" "_set" "{layer}" "")\n  (g3c-create-cabinet-door {x} {y} {z} {w} {thick} {h} {is_open})\n'

def render_lisp(plan: Dict[str, Any]) -> str:
    height = float(plan.get("height", 2100.0))
    depth = float(plan.get("depth", 600.0))
    body = []
    body.append('(defun C:G3C ( / oldcmdecho oldosmode)\n'
                '  (setq oldcmdecho (getvar "cmdecho") oldosmode (getvar "osmode"))\n'
                '  (setvar "cmdecho" 0) (setvar "osmode" 0)\n'
                '  (command "_.undo" "_begin")\n'
                '  (princ "\\nGenerating 3D Cabinet from image...")\n'
                '  (command "_.units" "2" "2" "1" "2" "0" "n")\n'
                '  (setvar "isolines" 8) (setvar "facetres" 3.0) (setvar "dispsilh" 1)\n'
                '  (g3c-create-all-layers)\n')
    for c in plan.get("cabinets", []):
        x = lisp_escape_num(c.get("x", 0.0))
        w = lisp_escape_num(c.get("width", 1000.0))
        h = lisp_escape_num(c.get("height", height))
        d = lisp_escape_num(c.get("depth", depth))
        body.append(f'  ;; Cabinet at x={x} width={w}\n')
        body.append(f'  (g3c-create-cabinet-frame {x} 0.0 0.0 {w} {h} {d})\n')
        for v in c.get("dividers", []): body.append(emit_divider(v))
        for dr in c.get("drawers", []): body.append(emit_drawer(dr))
        for door in c.get("doors", []): body.append(emit_door(door))
    body.append('  (g3c-setup-3d-view)\n'
                '  (command "_.undo" "_end")\n'
                '  (setvar "cmdecho" oldcmdecho) (setvar "osmode" oldosmode)\n'
                '  (princ "\\nExact 3D Cabinet complete!") (princ)\n'
                ')\n'
                '(defun C:GENERATE3DCABINET () (C:G3C))\n')
    banner = r'''
(princ "\n========================================")
(princ "\nG3C (from image) — commands: G3C, TOPVIEW, FRONTVIEW, SIDEVIEW, ISOVIEW")
(princ "\n(Old alias GENERATE3DCABINET also calls the new code.)")
(princ "\n========================================")
(princ)
'''
    return COMPAT_PATCH + "\n" + LISP_HELPERS + "\n" + "".join(body) + banner

# ---------------- CLI ----------------
def main():
    load_dotenv()
    ap = argparse.ArgumentParser(description="Image → GENERATE3DCABINET LISP")
    ap.add_argument("image", help="Input image (PNG/JPG)")
    ap.add_argument("-o", "--out", default="GENERATE3DCABINET_from_image.lsp", help="Output LISP file")
    ap.add_argument("--thickness", type=float, default=None, help="Force panel thickness (mm)")
    ap.add_argument("--height", type=float, default=None, help="Force overall height (mm)")
    ap.add_argument("--depth", type=float, default=None, help="Force overall depth (mm)")
    ap.add_argument("--debug", action="store_true", help="Save Claude raw reply to claude_raw_reply.txt")
    args = ap.parse_args()

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise SystemExit("Set ANTHROPIC_API_KEY in env or .env")

    b64, media_type = image_to_base64_png(args.image)
    plan = call_claude(b64, media_type, api_key, debug=args.debug)

    # Optional overrides
    if args.thickness is not None: plan["thickness"] = float(args.thickness)
    if args.height is not None:    plan["height"]    = float(args.height)
    if args.depth is not None:     plan["depth"]     = float(args.depth)

    lsp = render_lisp(plan)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(lsp)
    print(f"✅ Wrote LISP to: {args.out}\n   In AutoCAD: APPLOAD it, then run G3C (or GENERATE3DCABINET).")

if __name__ == "__main__":
    main()
