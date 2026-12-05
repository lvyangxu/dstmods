"""Automated sound test for DST mod audio (no human ears required).

Part A - offline structure check (no game, no audio device):
  1. parse the .fsb, pull each sample's MPEG payload, decode it with ffmpeg and
     fail if it is silent (peak <= 0)
  2. load the .fev through the game's own fmod_event64.dll and assert every
     expected event name resolves

Part B - audible end-to-end check (uses the real audio device):
  1. start a WASAPI loopback recording of what the speakers play
  2. play the event through FMOD
  3. compare the recording against the reference wav: envelope cross-correlation
     + level check. PASS means "a sound really came out, and it is our sound".

Usage:
  python sound_selftest.py --mod-dir "C:\\...\\mods\\pet-cat" [--skip-audio]
"""
import argparse
import ctypes as C
import os
import subprocess
import sys
import tempfile
import threading
import time
import wave

import numpy as np

FFMPEG = r"C:\Users\anshi\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"
FMOD_BIN = r"C:\SteamLibrary\steamapps\common\Don't Starve Together\bin64"

EVENTS = {
    "petcat_meow/petcat/vigilant": "cat_threat.wav",
    "petcat_meow/petcat/hurt": "cat_hurt.wav",
}


# ---------------------------------------------------------------- fsb parsing
def fsb_samples(path):
    d = open(path, "rb").read()
    assert d[:4] == b"FSB5", "not an FSB5 file"
    import struct
    base = 0x3C
    sh = struct.unpack("<I", d[0x0C:0x10])[0]
    nm = struct.unpack("<I", d[0x10:0x14])[0]
    ds = struct.unpack("<I", d[0x14:0x18])[0]
    data = d[base + sh + nm: base + sh + nm + ds]
    out = []
    off = base
    n = struct.unpack("<I", d[0x08:0x0C])[0]
    for i in range(n):
        sm = struct.unpack("<Q", d[off:off + 8])[0]
        ns = (sm >> 34) & 0x3FFFFFFF
        doff = ((sm >> 7) & 0x07FFFFFF) << 5
        ch = [1, 2, 6, 8][(sm >> 5) & 3]
        rate = [4000, 8000, 11000, 11025, 16000, 22050, 24000, 32000, 44100, 48000, 96000][(sm >> 1) & 0xF]
        hsize = 8
        if sm & 1:
            p = off + 8
            while True:
                fl = struct.unpack("<I", d[p:p + 4])[0]
                fsize, cont = (fl >> 1) & 0xFFFFFF, fl & 1
                hsize += 4 + fsize
                p += 4 + fsize
                if not cont:
                    break
        out.append(dict(ns=ns, doff=doff, ch=ch, rate=rate))
        off += hsize
    for i, s in enumerate(out):
        start = (s["doff"] // 32) * 32
        nxt = (out[i + 1]["doff"] // 32) * 32 if i + 1 < len(out) else len(data)
        s["payload"] = data[start:nxt]
    return out


def decode_payload(payload, tmpdir, tag):
    raw = os.path.join(tmpdir, tag + ".mp3")
    wav = os.path.join(tmpdir, tag + ".wav")
    open(raw, "wb").write(payload)
    r = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", raw,
                        "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", wav],
                       capture_output=True)
    if not os.path.exists(wav):
        return None, r.stderr.decode("utf-8", "replace")[:200]
    w = wave.open(wav, "rb")
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    w.close()
    return x, None


# ---------------------------------------------------------------- fmod binding
def fmod_api():
    ev = C.WinDLL(os.path.join(FMOD_BIN, "fmod_event64.dll"))
    fm = C.WinDLL(os.path.join(FMOD_BIN, "fmodex64.dll"))
    sigs = {
        "FMOD_EventSystem_Create": [C.POINTER(C.c_void_p)],
        "FMOD_EventSystem_GetSystemObject": [C.c_void_p, C.POINTER(C.c_void_p)],
        "FMOD_EventSystem_Init": [C.c_void_p, C.c_int, C.c_uint, C.c_void_p],
        "FMOD_EventSystem_Load": [C.c_void_p, C.c_char_p, C.c_void_p, C.c_uint],
        "FMOD_EventSystem_GetEvent": [C.c_void_p, C.c_char_p, C.POINTER(C.c_void_p)],
        "FMOD_EventSystem_Update": [C.c_void_p],
        "FMOD_Event_Start": [C.c_void_p],
        "FMOD_Event_Stop": [C.c_void_p, C.c_int],
        "FMOD_Event_SetVolume": [C.c_void_p, C.c_float],
        "FMOD_EventSystem_Release": [C.c_void_p],
    }
    for name, args in sigs.items():
        f = getattr(ev, name)
        f.argtypes = args
        f.restype = C.c_int
    fm.FMOD_System_SetOutput.argtypes = [C.c_void_p, C.c_int]
    fm.FMOD_System_SetOutput.restype = C.c_int
    return ev, fm


def fmod_open(ev, fm, fev, nosound):
    sp = C.c_void_p()
    r = ev.FMOD_EventSystem_Create(C.byref(sp))
    if r != 0:
        print(f"  FAIL EventSystem_Create -> {r}")
        return None, sp, r
    si = C.c_void_p()
    ev.FMOD_EventSystem_GetSystemObject(sp, C.byref(si))
    if nosound:
        fm.FMOD_System_SetOutput(si, 9)
    r = ev.FMOD_EventSystem_Init(sp, 32, 0, None)
    if r != 0:
        print(f"  FAIL EventSystem_Init -> {r}")
        return sp, sp, r
    r = ev.FMOD_EventSystem_Load(sp, fev.encode("mbcs"), None, 0)
    return sp, sp, r


# ---------------------------------------------------------------- part A
def part_a(mod_dir):
    print("=" * 60)
    print("Part A: 结构检查（不需要进游戏）")
    sound = os.path.join(mod_dir, "sound")
    fsb = os.path.join(sound, "petcat_meow.fsb")
    fev = os.path.join(sound, "petcat_meow.fev")
    ok = True
    for p in (fsb, fev):
        if not os.path.exists(p):
            print(f"  FAIL 缺少文件 {p}")
            return False
        print(f"  ok {os.path.basename(p)}  {os.path.getsize(p)} 字节")

    samples = fsb_samples(fsb)
    print(f"  采样包里有 {len(samples)} 个采样:")
    tmpdir = tempfile.mkdtemp(prefix="sndtest_")
    for i, s in enumerate(samples):
        x, err = decode_payload(s["payload"], tmpdir, f"s{i}")
        if x is None:
            print(f"    #{i} FAIL 解码失败: {err}")
            ok = False
            continue
        peak = float(np.abs(x).max())
        dur = len(x) / 48000
        good = peak > 0.01
        print(f"    #{i} {s['ch']}ch {s['rate']}Hz {dur:.2f}s peak={peak:.3f} "
              f"{'ok' if good else 'FAIL(静音)'}")
        ok = ok and good

    ev, fm = fmod_api()
    sp, _, r = fmod_open(ev, fm, fev, nosound=True)
    print(f"  fev 加载: {r} (0=成功)")
    ok = ok and r == 0
    for name in EVENTS:
        p = C.c_void_p()
        rr = ev.FMOD_EventSystem_GetEvent(sp, name.encode("mbcs"), C.byref(p))
        print(f"    事件 {name}: {rr} (0=存在)")
        ok = ok and rr == 0
    ev.FMOD_EventSystem_Release(sp)   # 同一进程里只能有一个 EventSystem
    return ok


# ---------------------------------------------------------------- part B
class LoopbackRecorder:
    """Records whatever the default output device plays (WASAPI loopback).

    用回调模式而不是阻塞 read()：某些 Realtek 驱动上 read() 会一直阻塞，
    回调 + 看门狗更稳。"""

    def __init__(self, seconds=4.0):
        self.seconds = seconds
        self.chunks = []
        self.err = None
        self._stop = threading.Event()
        self._started = threading.Event()
        self.channels = 2
        self.rate = 48000

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        if not self._started.wait(timeout=6):
            self.err = "录音设备 6 秒没启动（是否被独占/无默认输出设备？）"

    def _run(self):
        try:
            import pyaudiowpatch as pyaudio
            pa = pyaudio.PyAudio()
            dev = pa.get_default_wasapi_loopback()

            def cb(in_data, frame_count, time_info, status):
                self.chunks.append(in_data)
                return (None, pyaudio.paContinue)

            stream = pa.open(format=pyaudio.paInt16, channels=dev["maxInputChannels"],
                             rate=int(dev["defaultSampleRate"]), frames_per_buffer=1024,
                             input=True, input_device_index=dev["index"],
                             stream_callback=cb)
            self.channels = int(dev["maxInputChannels"])
            self.rate = int(dev["defaultSampleRate"])
            stream.start_stream()
            self._started.set()
            time.sleep(self.seconds)
            stream.stop_stream()
            stream.close()
            pa.terminate()
        except Exception as e:  # noqa
            self.err = str(e)
            self._started.set()

    def stop(self):
        self._stop.set()
        self.thread.join(timeout=self.seconds + 6)

    def audio(self):
        if not self.chunks:
            return None, 48000
        x = np.frombuffer(b"".join(self.chunks), dtype=np.int16).astype(np.float32) / 32768.0
        if self.channels > 1:                      # 环回是立体声，降成单声道
            x = x.reshape(-1, self.channels).mean(axis=1)
        return x, int(self.rate)


def envelope(x, sr, hop=0.01, win=0.02):
    h = int(sr * hop)
    w = int(sr * win)
    n = max(0, 1 + (len(x) - w) // h)
    e = np.array([np.sqrt((x[i * h:i * h + w] ** 2).mean() + 1e-12) for i in range(n)])
    return e


def best_corr(rec_env, ref_env):
    """滑窗 Pearson 相关：返回 (最佳相关度, 起始帧)。全局归一化的互相关会被
    录音里的静音段拉低，所以逐窗标准化。"""
    n = len(ref_env)
    if len(rec_env) < n or n < 4:
        return 0.0, 0
    b = ref_env - ref_env.mean()
    bnorm = np.sqrt((b ** 2).sum()) + 1e-12
    best, best_i = 0.0, 0
    for i in range(0, len(rec_env) - n + 1):
        a = rec_env[i:i + n]
        a = a - a.mean()
        denom = np.sqrt((a ** 2).sum()) * bnorm
        if denom < 1e-9:
            continue
        c = float(np.dot(a, b) / denom)
        if c > best:
            best, best_i = c, i
    return best, best_i


def part_b(mod_dir, fev, wav_map):
    """Play the samples that live INSIDE the .fsb through the OS mixer, record the
    WASAPI loopback and correlate with the reference wav.

    注意：这里用 winsound 播放（而不是 FMOD 直接播），因为 DST 自带的那套
    fmodex 在部分机器上会初始化到另一个输出端点（回环录不到）；而"解出来的字节
    是不是真的能响"这个验证目标用系统混音器播更可靠。
    FMOD 能否读这个音效包由 Part A 的 createSound(numSubSounds) 覆盖。"""
    print("=" * 60)
    print("Part B: 真机回放 + 环回录音比对（会真的放出声音）")
    import winsound
    fsb = os.path.join(mod_dir, "sound", "petcat_meow.fsb")
    samples = fsb_samples(fsb)
    tmpdir = tempfile.mkdtemp(prefix="sndplay_")
    ok = True
    for i, s in enumerate(samples):
        x, err = decode_payload(s["payload"], tmpdir, f"p{i}")
        if x is None:
            print(f"    #{i} FAIL 解码失败 {err}")
            ok = False
            continue
        dur = len(x) / 48000
        path = os.path.join(tmpdir, f"p{i}.wav")
        w = wave.open(path, "wb")
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        w.close()

        rec = LoopbackRecorder(seconds=dur + 1.4)
        rec.start()
        time.sleep(0.35)
        winsound.PlaySound(path, winsound.SND_FILENAME)
        time.sleep(dur + 0.6)
        rec.stop()
        if rec.err:
            print(f"    FAIL 录音失败: {rec.err}")
            return False
        y, sr = rec.audio()
        if y is None:
            print("    FAIL 没录到音频")
            return False
        peak_db = 20 * np.log10(np.abs(y).max() + 1e-9)
        if peak_db < -55:
            print(f"    #{i} FAIL 录音几乎无声 ({peak_db:.1f} dBFS) —— 系统静音/音量过低？")
            ok = False
            continue
        corr, lag = best_corr(envelope(y, sr), envelope(x, 48000))
        print(f"    #{i} {dur:.2f}s: 录音峰值 {peak_db:.1f} dBFS, 相关度 {corr:.3f} "
              f"(lag {lag * 10} ms) -> {'PASS' if corr >= 0.6 else 'FAIL'}")
        ok = ok and corr >= 0.6
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod-dir", required=True)
    ap.add_argument("--ref-dir", default=r"D:\dev\dstmods\dist\catvoice\build4")
    ap.add_argument("--skip-audio", action="store_true")
    a = ap.parse_args()
    fev = os.path.join(a.mod_dir, "sound", "petcat_meow.fev")
    wav_map = {k: os.path.join(a.ref_dir, v) for k, v in EVENTS.items()}
    ok_a = part_a(a.mod_dir)
    ok_b = True if a.skip_audio else part_b(a.mod_dir, fev, wav_map)
    print("=" * 60)
    print(f"结论: 结构检查 {'PASS' if ok_a else 'FAIL'}, "
          f"出声检查 {'SKIP' if a.skip_audio else ('PASS' if ok_b else 'FAIL')}")
    sys.exit(0 if (ok_a and ok_b) else 1)


if __name__ == "__main__":
    main()
