import { copyFile, mkdir, cp } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const root = dirname(dirname(fileURLToPath(import.meta.url)));
const worker = require.resolve("pdfjs-dist/build/pdf.worker.min.mjs");
const pkgRoot = dirname(dirname(worker));
const destDir = join(root, "public", "pdfjs");
await mkdir(destDir, { recursive: true });
await copyFile(worker, join(destDir, "pdf.worker.min.mjs"));
await cp(join(pkgRoot, "cmaps"), join(destDir, "cmaps"), { recursive: true });
await cp(join(pkgRoot, "standard_fonts"), join(destDir, "standard_fonts"), { recursive: true });
console.log(`Prepared PDF.js worker, cmaps and standard_fonts -> ${destDir}`);
