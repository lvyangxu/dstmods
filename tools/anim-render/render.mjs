// 离线渲染 DST 动画：解析 anim.bin + build.bin + atlas，输出 PNG（可选抽帧）与 GIF。
// 用法：
//   node render.mjs --anim <anim.zip> --build <build.zip> --list
//   node render.mjs --anim ... --build ... --name idle_loop --facing 8 --step 6 --out dist/preview
//   node render.mjs --anim ... --build ... --name idle_loop --facing 8 --frames 0,13,27 --out ...
// 说明：该库每帧光栅化约 6s，默认只渲染抽帧（--step），--gif 才生成完整序列（慢）。
import fs from "node:fs";
import path from "node:path";
import { openAnimationBundle, renderAnimationFrame, renderAnimationGif } from "@driftee/dstjs";

function arg(name, def = null) {
  const i = process.argv.indexOf("--" + name);
  if (i === -1) return def;
  const v = process.argv[i + 1];
  return v && !v.startsWith("--") ? v : true;
}

const animPath = arg("anim");
const buildPath = arg("build");
const outDir = arg("out", "dist/preview");
const name = arg("name");
const listOnly = !!arg("list", false);
const scale = Number(arg("scale", 1));
const bank = arg("bank", undefined);
const facing = Number(arg("facing", 0));
const step = Number(arg("step", 6));
const doGif = !!arg("gif", false);
const framesArg = arg("frames", null);

if (!animPath || !buildPath) {
  console.error("需要 --anim 和 --build");
  process.exit(1);
}

const t0 = Date.now();
const bundle = await openAnimationBundle([animPath, buildPath]);
console.log(`load ${Date.now() - t0}ms | bank ${bundle.animation.animations[0]?.bankName} | 动画 ${bundle.animation.animations.length} 个`);

const anims = bundle.animation.animations;
if (listOnly || !name) {
  for (const a of anims) console.log(`  ${a.name}  facing=${a.facing}  frames=${a.frames.length}  fps=${a.frameRate}`);
  process.exit(0);
}

const anim = anims.find((a) => a.name === name && a.facing === facing);
if (!anim) {
  console.error("找不到动画:", name, "facing=", facing);
  process.exit(1);
}

let indices;
if (framesArg) {
  indices = String(framesArg).split(",").map((s) => parseInt(s, 10)).filter((n) => Number.isInteger(n));
} else {
  indices = [];
  for (let i = 0; i < anim.frames.length; i += step) indices.push(i);
}

fs.mkdirSync(outDir, { recursive: true });
const ts = Date.now();
for (const i of indices) {
  const s = Date.now();
  const r = await renderAnimationFrame(bundle, {
    animation: name,
    bank: bank || anim.bankName || undefined,
    facing,
    frameIndex: i,
    scale,
    padding: 8,
  });
  const p = path.join(outDir, `${name}_${String(i).padStart(2, "0")}.png`);
  fs.writeFileSync(p, r.png);
  console.log(`frame ${i}  ${r.width}x${r.height}  ${Date.now() - s}ms`);
}

if (doGif) {
  const s = Date.now();
  const g = await renderAnimationGif(bundle, {
    animation: name,
    bank: bank || anim.bankName || undefined,
    facing,
    scale,
    padding: 8,
  });
  const gp = path.join(outDir, `${name}.gif`);
  fs.writeFileSync(gp, g.gif);
  console.log(`gif ${gp}  ${g.width}x${g.height}  ${g.frames} frames  ${Date.now() - s}ms`);
}
console.log(`done in ${Date.now() - ts}ms`);
