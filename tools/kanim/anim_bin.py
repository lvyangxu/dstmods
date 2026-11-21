"""
anim.bin 解析 + 编码（往返逐字节一致才可用于自定义 bank）。

格式（小端，version 4）：
    "ANIM" | u32 version
    u32 element_count | u32 frame_count | u32 event_count | u32 animation_count
    每个动画：
        string name (u32 len + bytes)
        u8 facing
        u32 bank_hash
        f32 frame_rate
        u32 frame_count
        每帧：
            f32 x, y, w, h              （bounds）
            u32 event_count, 每个 u32 hash
            u32 element_count, 每个元素：
                u32 symbol_hash | u32 build_frame | u32 layer_hash
                f32 a, b, c, d, tx, ty
    v4 结尾：u32 hash_table_count, 每项 u32 hash + string name

用法：
    python tools/kanim/anim_bin.py roundtrip <in.txt> <out.bin> [--from-json x.json]
    python tools/kanim/anim_bin.py dump <file.bin|file.zip>
"""

import json
import struct
import sys
import zipfile

MAX_ITEMS = 1_000_000


class Reader:
    def __init__(self, data):
        self.d = data
        self.o = 0

    def need(self, n):
        if self.o + n > len(self.d):
            raise ValueError(f"越界：offset={self.o} need={n} len={len(self.d)}")

    def u32(self):
        self.need(4)
        v = struct.unpack_from("<I", self.d, self.o)[0]
        self.o += 4
        return v

    def u8(self):
        self.need(1)
        v = self.d[self.o]
        self.o += 1
        return v

    def f32(self):
        self.need(4)
        v = struct.unpack_from("<f", self.d, self.o)[0]
        self.o += 4
        return v

    def string(self):
        n = self.u32()
        if n > 1_000_000:
            raise ValueError(f"字符串长度异常 {n}")
        self.need(n)
        s = self.d[self.o:self.o + n]
        self.o += n
        return s

    def remaining(self):
        return len(self.d) - self.o


def parse(data):
    r = Reader(data)
    if data[:4] != b"ANIM":
        raise ValueError("不是 anim.bin")
    r.o = 4
    version = r.u32()
    if version not in (3, 4):
        raise ValueError(f"不支持的版本 {version}")
    n_elems_total = r.u32()
    n_frames_total = r.u32()
    n_events_total = r.u32()
    n_anims = r.u32()
    if n_anims > MAX_ITEMS:
        raise ValueError(f"动画数异常 {n_anims}")
    anims = []
    for _ in range(n_anims):
        name = r.string()
        facing = r.u8()
        bank_hash = r.u32()
        fps = r.f32()
        nframes = r.u32()
        if nframes > MAX_ITEMS:
            raise ValueError(f"帧数异常 {nframes}")
        frames = []
        for _ in range(nframes):
            bx, by, bw, bh = r.f32(), r.f32(), r.f32(), r.f32()
            ne = r.u32()
            if ne > MAX_ITEMS:
                raise ValueError(f"事件数异常 {ne}")
            events = [r.u32() for _ in range(ne)]
            nel = r.u32()
            if nel > MAX_ITEMS:
                raise ValueError(f"元素数异常 {nel}")
            elems = []
            for _ in range(nel):
                elems.append((r.u32(), r.u32(), r.u32(), r.f32(), r.f32(), r.f32(), r.f32(), r.f32(), r.f32(), r.f32()))
            frames.append(((bx, by, bw, bh), events, elems))
        anims.append((name, facing, bank_hash, fps, frames))
    hash_table = []
    if version >= 4 and r.remaining() > 0:
        n = r.u32()
        if n > MAX_ITEMS:
            raise ValueError(f"哈希表异常 {n}")
        for _ in range(n):
            h = r.u32()
            hash_table.append((h, r.string()))
    if r.remaining() != 0:
        raise ValueError(f"解析后仍有 {r.remaining()} 字节")
    return {
        "version": version,
        "totals": (n_elems_total, n_frames_total, n_events_total),
        "anims": anims,
        "hash_table": hash_table,
    }


def encode(m):
    out = bytearray(b"ANIM")
    n_elems = sum(len(fr[2]) for a in m["anims"] for fr in a[4])
    n_frames = sum(len(a[4]) for a in m["anims"])
    n_events = sum(len(fr[1]) for a in m["anims"] for fr in a[4])
    out += struct.pack("<I", m["version"])
    out += struct.pack("<IIII", n_elems, n_frames, n_events, len(m["anims"]))
    for name, facing, bank_hash, fps, frames in m["anims"]:
        out += struct.pack("<I", len(name)) + name
        out += struct.pack("<B", facing)
        out += struct.pack("<I", bank_hash)
        out += struct.pack("<f", fps)
        out += struct.pack("<I", len(frames))
        for (bounds, events, elems) in frames:
            out += struct.pack("<ffff", *bounds)
            out += struct.pack("<I", len(events))
            for e in events:
                out += struct.pack("<I", e)
            out += struct.pack("<I", len(elems))
            for e in elems:
                out += struct.pack("<III", e[0], e[1], e[2])
                out += struct.pack("<fffffff", *e[3:10])
    if m["version"] >= 4:
        out += struct.pack("<I", len(m["hash_table"]))
        for h, s in m["hash_table"]:
            out += struct.pack("<I", h)
            out += struct.pack("<I", len(s)) + s
    return bytes(out)


def load(path):
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            return z.read("anim.bin")
    return open(path, "rb").read()


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    cmd = sys.argv[1]
    data = load(sys.argv[2])
    if cmd == "roundtrip":
        model = parse(data)
        again = encode(model)
        open(sys.argv[3], "wb").write(again)
        print("orig", len(data), "rebuilt", len(again), "identical:", again == data)
        if again != data:
            for i, (a, b) in enumerate(zip(data, again)):
                if a != b:
                    print("first diff at", i, a, b)
                    break
    elif cmd == "dump":
        m = parse(data)
        print("version", m["version"], "anims", len(m["anims"]), "hash_table", len(m["hash_table"]))
        for name, facing, bank_hash, fps, frames in m["anims"][:8]:
            print(f"  {name.decode('ascii','replace'):16s} facing={facing:3d} fps={fps:5.1f} frames={len(frames)}")
        print("  strings:", [s.decode('ascii', 'replace') for _, s in m["hash_table"]][:12])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
