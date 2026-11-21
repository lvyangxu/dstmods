"""
build.bin (version 5/6) 解析 + 编码（往返逐字节一致才可用于自定义 build）。

格式（小端，v6）：
    "BILD" | u32 version
    u32 symbol_count | u32 frame_count
    string name                     (u32 len + bytes)
    u32 atlas_count, 每个 string     (例如 "atlas-0.tex")
    每个 symbol: u32 hash | u32 frame_count
        每帧: u32 frameNumber | u32 duration | f32 x,y,w,h | u32 alphaIndex | u32 alphaCount
    u32 vertex_count, 每个顶点 6 个 f32 (x, y, z, u, v, w)
    v6 结尾: u32 hash_table_count, 每项 u32 hash + string

用法：
    python tools/kanim/build_bin.py roundtrip <in.bin> <out.bin>
    python tools/kanim/build_bin.py dump <in.bin|in.zip>
"""

import struct
import sys
import zipfile

MAX_ITEMS = 1_000_000


class R:
    def __init__(self, d):
        self.d = d
        self.o = 0

    def need(self, n):
        if self.o + n > len(self.d):
            raise ValueError(f"越界 offset={self.o} need={n} len={len(self.d)}")

    def u32(self):
        self.need(4)
        v = struct.unpack_from("<I", self.d, self.o)[0]
        self.o += 4
        return v

    def f32(self):
        self.need(4)
        v = struct.unpack_from("<f", self.d, self.o)[0]
        self.o += 4
        return v

    def string(self):
        n = self.u32()
        if n > MAX_ITEMS:
            raise ValueError(f"字符串长度异常 {n}")
        self.need(n)
        s = self.d[self.o:self.o + n]
        self.o += n
        return s

    def remaining(self):
        return len(self.d) - self.o


def parse(data):
    if data[:4] != b"BILD":
        raise ValueError("不是 build.bin")
    r = R(data)
    r.o = 4
    version = r.u32()
    if version not in (5, 6):
        raise ValueError(f"不支持的 build 版本 {version}")
    nsym = r.u32()
    nframe_expected = r.u32()
    name = r.string()
    natlas = r.u32()
    atlases = [r.string() for _ in range(natlas)]
    if nsym > MAX_ITEMS:
        raise ValueError("symbol 数异常")
    symbols = []
    for _ in range(nsym):
        h = r.u32()
        n = r.u32()
        if n > MAX_ITEMS:
            raise ValueError("帧数异常")
        frames = []
        for _ in range(n):
            fnum = r.u32()
            dur = r.u32()
            bounds = (r.f32(), r.f32(), r.f32(), r.f32())
            ai = r.u32()
            ac = r.u32()
            frames.append((fnum, dur, bounds, ai, ac))
        symbols.append((h, frames))
    nv = r.u32()
    if nv > MAX_ITEMS * 10:
        raise ValueError(f"顶点数异常 {nv}")
    verts = [r.f32() for _ in range(nv * 6)]
    hash_table = []
    if version >= 6 and r.remaining() > 0:
        n = r.u32()
        for _ in range(n):
            h = r.u32()
            hash_table.append((h, r.string()))
    if r.remaining() != 0:
        raise ValueError(f"解析后仍有 {r.remaining()} 字节")
    return {
        "version": version, "name": name, "atlases": atlases,
        "symbols": symbols, "vertices": verts, "hash_table": hash_table,
    }


def encode(m):
    out = bytearray(b"BILD")
    nframes = sum(len(s[1]) for s in m["symbols"])
    out += struct.pack("<I", m["version"])
    out += struct.pack("<II", len(m["symbols"]), nframes)
    out += struct.pack("<I", len(m["name"])) + m["name"]
    out += struct.pack("<I", len(m["atlases"]))
    for a in m["atlases"]:
        out += struct.pack("<I", len(a)) + a
    for h, frames in m["symbols"]:
        out += struct.pack("<II", h, len(frames))
        for (fnum, dur, bounds, ai, ac) in frames:
            out += struct.pack("<II", fnum, dur)
            out += struct.pack("<ffff", *bounds)
            out += struct.pack("<II", ai, ac)
    out += struct.pack("<I", len(m["vertices"]) // 6)
    out += struct.pack("<" + "f" * len(m["vertices"]), *m["vertices"])
    if m["version"] >= 6:
        out += struct.pack("<I", len(m["hash_table"]))
        for h, s in m["hash_table"]:
            out += struct.pack("<I", h) + struct.pack("<I", len(s)) + s
    return bytes(out)


def load(path):
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            return z.read("build.bin")
    return open(path, "rb").read()


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    data = load(sys.argv[2])
    if sys.argv[1] == "roundtrip":
        m = parse(data)
        again = encode(m)
        open(sys.argv[3], "wb").write(again)
        print("orig", len(data), "rebuilt", len(again), "identical:", again == data)
        if again != data:
            for i, (a, b) in enumerate(zip(data, again)):
                if a != b:
                    print("first diff at", i, a, b)
                    break
    elif sys.argv[1] == "dump":
        m = parse(data)
        print("version", m["version"], "name", m["name"].decode("ascii", "replace"),
              "atlases", [a.decode("ascii", "replace") for a in m["atlases"]])
        for h, frames in m["symbols"]:
            print(f"  symbol 0x{h:08x} frames={len(frames)}")
        print("  strings:", [(hex(h), s.decode('ascii', 'replace')) for h, s in m["hash_table"]])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
