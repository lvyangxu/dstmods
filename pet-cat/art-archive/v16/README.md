# v16：尾巴撒娇三帧（2026-12-05）

- hug_pre.png / hug_loop.png / hug_pst.png：交给 build 的三张新帧（已扣背景、已按 ppu=1.435 缩放）
- char_day3.json / char_night3.json：rebuild_from_atlas.py 生成的重打包配置（含 29 老帧 + 3 新帧）

重新打包：
    python tools\rebuild_from_atlas.py pet-cat\anim\petcat_day.zip dist\src_day dist\char_day.json dist\day.zip petcat_day
（新帧路径在 rebuild_from_atlas.py 的 HUG_DIR 里，指向 dist\omni\hug_frames，换机后改成这里即可）
