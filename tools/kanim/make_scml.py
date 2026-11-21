"""
生成 Spriter .scml（供 DST 的 scml.exe 编译成 anim.bin/build.bin）。

数据模型（Python 侧）：
{
  "entity": "petcat",
  "folders": [
     {"name": "body", "files": [{"path": "body.png", "pivot": [0.5, 1.0]}, ...]},
     ...
  ],
  "animations": [
     {"name": "idle_loop", "length_ms": 1333, "looping": True,
      "objects": [
         {"name": "body", "folder": 0, "file": 0, "z": 0,
          "keys": [{"frame": 0, "x": 0, "y": 0, "angle": 0, "scale": [1, 1]}, ...]},
         ...
      ]}
  ]
}

坐标：与 Spriter 一致，x 向右、y 向下，单位像素；angle 顺时针为正（Spriter 约定）。
"""

import json
import os
import sys

from PIL import Image


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def pivot_invert(p):
    """Spriter 的 pivot_x 是"距离左边/上边的比例"，DST 样例用 pivot_y 表示距底边比例。"""
    return p


def build_scml(spec, out_path, ms_per_frame):
    lines = []
    lines.append('<?xml version="1.0" ?>')
    lines.append('<spriter_data generator="petcat-tools" generator_version="b5" scml_version="1.0">')

    for fi, folder in enumerate(spec["folders"]):
        lines.append(f'\t<folder id="{fi}" name="{esc(folder["name"])}">')
        for i, f in enumerate(folder["files"]):
            im = Image.open(f["path"])
            px, py = f.get("pivot", [0.5, 1.0])
            lines.append(
                f'\t\t<file height="{im.height}" id="{i}" name="{esc(os.path.basename(f["path"]))}" '
                f'pivot_x="{px:.6f}" pivot_y="{py:.6f}" width="{im.width}"/>')
        lines.append("\t</folder>")

    lines.append(f'\t<entity id="0" name="{esc(spec.get("entity", "petcat"))}">')
    for ai, anim in enumerate(spec["animations"]):
        length = anim.get("length_ms", int(ms_per_frame * max(
            (k["frame"] for o in anim["objects"] for k in o["keys"]), default=1)))
        lines.append(f'\t\t<animation id="{ai}" length="{length}" name="{esc(anim["name"])}" '
                     f'looping="{"true" if anim.get("looping", True) else "false"}">')
        # mainline：每个 key 记录该时刻所有 object_ref
        frames = sorted({k["frame"] for o in anim["objects"] for k in o["keys"]})
        lines.append("\t\t\t<mainline>")
        for kf in frames:
            lines.append(f'\t\t\t\t<key id="{kf}">')
            for oi, obj in enumerate(anim["objects"]):
                key = next((k for k in obj["keys"] if k["frame"] == kf), None)
                if key is None:
                    # 用最近的前一个 key 的数值
                    prev = [k for k in obj["keys"] if k["frame"] <= kf]
                    key = prev[-1] if prev else obj["keys"][0]
                lines.append(
                    f'\t\t\t\t\t<object_ref id="{oi}" timeline="{oi}" key="{kf}" '
                    f'name="{esc(obj["name"])}" folder="{obj["folder"]}" file="{obj["file"]}" '
                    f'abs_x="{key.get("x", 0):.3f}" abs_y="{key.get("y", 0):.3f}" '
                    f'abs_angle="{key.get("angle", 0):.3f}" abs_a="1" '
                    f'abs_scale_x="{key.get("scale", [1, 1])[0]:.4f}" '
                    f'abs_scale_y="{key.get("scale", [1, 1])[1]:.4f}" '
                    f'abs_pivot_x="0.5" abs_pivot_y="1.0" z_index="{obj.get("z", 0)}"/>')
            lines.append("\t\t\t\t</key>")
        lines.append("\t\t\t</mainline>")

        for oi, obj in enumerate(anim["objects"]):
            lines.append(f'\t\t\t<timeline id="{oi}" name="{esc(obj["name"])}">')
            for key in sorted(obj["keys"], key=lambda k: k["frame"]):
                lines.append(f'\t\t\t\t<key id="{key["frame"]}" spin="0">')
                lines.append(
                    f'\t\t\t\t\t<object id="{oi}" folder="{obj["folder"]}" file="{obj["file"]}" '
                    f'x="{key.get("x", 0):.3f}" y="{key.get("y", 0):.3f}" '
                    f'angle="{key.get("angle", 0):.3f}" '
                    f'scale_x="{key.get("scale", [1, 1])[0]:.4f}" '
                    f'scale_y="{key.get("scale", [1, 1])[1]:.4f}"/>')
                lines.append("\t\t\t\t</key>")
            lines.append("\t\t\t</timeline>")
        lines.append("\t\t</animation>")
    lines.append("\t</entity>")
    lines.append("</spriter_data>")
    open(out_path, "w", encoding="utf-8").write("\n".join(lines))
    print("scml ->", out_path, len(lines), "lines")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    build_scml(spec, sys.argv[2], int(spec.get("ms_per_frame", 83)))
