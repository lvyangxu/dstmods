import { openAnimationFile } from "@driftee/dstjs";
const f = await openAnimationFile("E:/SteamLibrary/steamapps/common/Don't Starve Together/data/anim/catcoon_basic.zip");
console.log("version", f.version, "anims", f.animations.length);
const a = f.animations.find(x => x.name === "idle_loop" && x.facing === 8);
console.log("name", a.name, "fps", a.frameRate, "frames", a.frames.length, "bank", a.bankName, "facing", a.facing);
const fr = a.frames[0];
console.log("frame0 bounds", JSON.stringify(fr.bounds), "events", JSON.stringify(fr.events), "elements", fr.elements.length);
console.log(JSON.stringify(fr.elements[0], null, 1));
console.log("hashTable size", f.hashTable.size);
