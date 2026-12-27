import { copyFileSync, existsSync, mkdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const out = join(root, "dist");
const vendor = join(out, "vendor");

mkdirSync(vendor, { recursive: true });

for (const name of ["index.html", "styles.css"]) {
  copyFileSync(join(root, name), join(out, name));
}

const plotlySource = join(root, "node_modules", "plotly.js-dist-min", "plotly.min.js");
if (!existsSync(plotlySource)) {
  console.error(`Missing plotly bundle: ${plotlySource}. Run npm install first.`);
  process.exit(1);
}
copyFileSync(plotlySource, join(vendor, "plotly.min.js"));

console.log(
  `Copied index.html, styles.css, vendor/plotly.min.js into ${out}`,
);
