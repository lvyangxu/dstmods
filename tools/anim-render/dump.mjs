import { openAnimationBundle } from "@driftee/dstjs";
const b = await openAnimationBundle([
  "E:/SteamLibrary/steamapps/common/Don't Starve Together/data/anim/catcoon_basic.zip",
  "E:/dev/dstmods/pet-cat/anim/petcat_build.zip",
]);
for (const nm of ["walk_loop","idle_loop"]) {
  const a = b.animation.animations.find(x => x.name===nm && x.facing===8);
  const f = a.frames[0];
  console.log("==", nm, "frames", a.frames.length, "bounds", JSON.stringify(f.bounds));
  for (const e of f.elements) {
    console.log(`  ${e.symbolName}  buildFrame=${e.buildFrame}  z=${e.z}  t=[${e.transform.tx.toFixed(1)}, ${e.transform.ty.toFixed(1)}]`);
  }
}
