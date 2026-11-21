import { openAnimationBundle } from "@driftee/dstjs";
const b = await openAnimationBundle([
  "E:/SteamLibrary/steamapps/common/Don't Starve Together/data/anim/catcoon_basic.zip",
  "E:/dev/dstmods/pet-cat/anim/petcat_build.zip",
]);
for (const a of b.animation.animations) {
  console.log(`${a.name}\tbank=${a.bankName}\tfacing=${a.facing}\tframes=${a.frames.length}`);
}
