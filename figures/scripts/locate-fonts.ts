import { copyFileSync, existsSync, mkdirSync, readdirSync, statSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";

const FILES = [
  "TeXGyreTermesX-Regular.otf",
  "TeXGyreTermesX-Bold.otf",
  "TeXGyreTermesX-Italic.otf",
] as const;

export const figuresRoot = path.resolve(import.meta.dirname, "..");
export const fontDir = path.join(figuresRoot, "public", "fonts");

function walk(dir: string, depth: number, found: Map<string, string>): void {
  if (depth > 6 || found.size === FILES.length) return;
  let entries: string[];
  try {
    entries = readdirSync(dir);
  } catch {
    return;
  }
  for (const entry of entries) {
    if (found.size === FILES.length) return;
    const full = path.join(dir, entry);
    if ((FILES as readonly string[]).includes(entry) && !found.has(entry)) {
      found.set(entry, full);
      continue;
    }
    let info;
    try {
      info = statSync(full);
    } catch {
      continue;
    }
    if (info.isDirectory()) walk(full, depth + 1, found);
  }
}

export function sourceFontDir(): string {
  const fromEnv = process.env.CAC_TERMES_DIR;
  if (fromEnv && FILES.every((name) => existsSync(path.join(fromEnv, name)))) return fromEnv;
  const roots = [
    path.join(homedir(), "Library/Caches/TectonicProject.Tectonic/bundles/data"),
    "/usr/local/texlive",
    "/opt/homebrew/share/texmf",
  ];
  const found = new Map<string, string>();
  for (const root of roots) walk(root, 0, found);
  const regular = found.get(FILES[0]);
  if (!regular || found.size < FILES.length) {
    throw new Error(
      "TeXGyreTermesX was not found. Install the manuscript font or set CAC_TERMES_DIR to the folder that contains TeXGyreTermesX-Regular.otf.",
    );
  }
  return path.dirname(regular);
}

export function ensureFonts(): string[] {
  const source = sourceFontDir();
  mkdirSync(fontDir, { recursive: true });
  const copied = FILES.map((name) => {
    const target = path.join(fontDir, name);
    copyFileSync(path.join(source, name), target);
    return target;
  });
  return copied;
}

if ((process.argv[1] ?? "").endsWith("locate-fonts.ts")) {
  const copied = ensureFonts();
  console.log(copied.join("\n"));
}
