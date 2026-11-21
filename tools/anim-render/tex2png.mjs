import fs from "node:fs";
import { convertKtexToPng } from "@driftee/dstjs";
const src = process.argv[2];
const out = process.argv[3];
const buf = fs.readFileSync(src);
const res = await convertKtexToPng(new Uint8Array(buf));
fs.writeFileSync(out, res.png);
console.log("png", res.width, res.height, res.compression);
