import { createHash } from "node:crypto";
import { readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { join, relative, resolve, sep } from "node:path";

import type { Plugin } from "vite";

const FIXED_ASSETS = [
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/manifest.webmanifest",
  "/offline.html",
] as const;

export interface PwaAssetContent {
  readonly path: string;
  readonly content: string | Uint8Array;
}

export interface PwaAssetManifest {
  readonly schema_version: 1;
  readonly cache_name: string;
  readonly assets: readonly string[];
}

function validatedAssetPath(value: string): string {
  if (typeof value !== "string" || !value.startsWith("/") || value.startsWith("//") || value.includes("\\")) {
    throw new Error("invalid PWA asset path");
  }
  const parsed = new URL(value, "https://pwa.invalid");
  let decodedPath: string;
  try {
    decodedPath = decodeURIComponent(parsed.pathname);
  } catch {
    throw new Error("invalid PWA asset path");
  }
  const segments = decodedPath.split("/");
  if (
    parsed.origin !== "https://pwa.invalid"
    || parsed.search !== ""
    || parsed.hash !== ""
    || parsed.pathname !== value
    || segments.some((segment) => segment === "." || segment === "..")
    || /(^|\/)(rest|auth|rpc)(\/|$)/i.test(decodedPath)
    || decodedPath.endsWith(".map")
  ) {
    throw new Error("invalid PWA asset path");
  }
  const isFixed = (FIXED_ASSETS as readonly string[]).includes(decodedPath);
  if (!isFixed && !/^\/assets\/[A-Za-z0-9._-]+\.(?:js|css)$/.test(decodedPath)) {
    throw new Error("invalid PWA asset path");
  }
  return decodedPath;
}

function contentBytes(content: string | Uint8Array): Uint8Array {
  return typeof content === "string" ? Buffer.from(content, "utf8") : content;
}

function assetEntries(inputs: readonly PwaAssetContent[]): Map<string, Uint8Array> {
  const entries = new Map<string, Uint8Array>();
  for (const input of inputs) {
    const path = validatedAssetPath(input.path);
    const content = contentBytes(input.content);
    const prior = entries.get(path);
    if (prior !== undefined && !Buffer.from(prior).equals(Buffer.from(content))) {
      throw new Error("conflicting PWA asset content");
    }
    entries.set(path, content);
  }
  return entries;
}

function cacheNameFor(entries: ReadonlyMap<string, Uint8Array>): string {
  const canonical = [...entries.entries()].sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0).map(([path, content]) => {
    const digest = createHash("sha256").update(content).digest("hex");
    return `${path}\0${digest}\n`;
  }).join("");
  return `ppl-static-${createHash("sha256").update(canonical, "utf8").digest("hex").slice(0, 16)}`;
}

export function buildPwaAssetManifest(inputs: readonly PwaAssetContent[]): PwaAssetManifest {
  const entries = assetEntries(inputs);
  const assets = [...entries.keys()].sort();
  if (
    FIXED_ASSETS.some((asset) => !entries.has(asset))
    || !assets.some((asset) => asset.endsWith(".js"))
    || !assets.some((asset) => asset.endsWith(".css"))
  ) {
    throw new Error("incomplete PWA asset manifest");
  }
  return {
    schema_version: 1,
    cache_name: cacheNameFor(entries),
    assets,
  };
}

export function buildPwaAssetDigests(inputs: readonly PwaAssetContent[]): Readonly<Record<string, string>> {
  return Object.fromEntries([...assetEntries(inputs).entries()]
    .sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0)
    .map(([path, content]) => [path, createHash("sha256").update(content).digest("hex")]));
}

function bindServiceWorker(
  outputDir: string,
  manifest: PwaAssetManifest,
  inputs: readonly PwaAssetContent[],
  workerVersion: string,
): void {
  const workerPath = join(outputDir, "sw.js");
  let source = readFileSync(workerPath, "utf8");
  const replacements = new Map([
    ['"__PWA_CACHE_NAME__"', JSON.stringify(manifest.cache_name)],
    ['"__PWA_ASSET_DIGESTS__"', JSON.stringify(JSON.stringify(buildPwaAssetDigests(inputs)))],
    ['"__PWA_WORKER_VERSION__"', JSON.stringify(workerVersion)],
  ]);
  for (const [marker, replacement] of replacements) {
    if (source.split(marker).length !== 2) throw new Error("PWA service-worker binding marker mismatch");
    source = source.replace(marker, replacement);
  }
  writeFileSync(workerPath, source, { flag: "w" });
}

function filesUnder(path: string): string[] {
  return readdirSync(path).sort().flatMap((name) => {
    const full = join(path, name);
    return statSync(full).isDirectory() ? filesUnder(full) : [full];
  });
}

function buildPwaWorkerVersion(root: string, buildSalt: string): string {
  const sourceFiles = filesUnder(join(root, "src")).filter((path) => !/\.test\.[^.]+$/.test(path));
  const publicFiles = filesUnder(join(root, "public"));
  const files = [
    ...sourceFiles,
    ...publicFiles,
    join(root, "build/pwa-assets.ts"),
    join(root, "index.html"),
    join(root, "package-lock.json"),
    join(root, "package.json"),
    join(root, "vite.config.ts"),
  ].sort();
  const digest = createHash("sha256").update(buildSalt, "utf8");
  for (const file of files) {
    const path = relative(root, file).split(sep).join("/");
    digest.update(`${path}\0`, "utf8");
    digest.update(readFileSync(file));
    digest.update("\n", "utf8");
  }
  return digest.digest("hex");
}

export function pwaAssetsPlugin(options: { readonly buildSalt: string }): Plugin {
  const root = resolve(process.cwd());
  const workerVersion = buildPwaWorkerVersion(root, options.buildSalt);
  return {
    name: "evidence-ledger-pwa-assets",
    apply: "build",
    config: () => ({
      define: {
        "import.meta.env.VITE_PWA_VERSION": JSON.stringify(workerVersion),
      },
    }),
    generateBundle(_options, bundle) {
      const bundleAssets: PwaAssetContent[] = Object.values(bundle)
        .filter((entry) => entry.fileName.endsWith(".js") || entry.fileName.endsWith(".css"))
        .map((entry) => ({
          path: `/${entry.fileName}`,
          content: entry.type === "chunk" ? entry.code : entry.source,
        }));
      const fixedAssets: PwaAssetContent[] = FIXED_ASSETS.map((path) => ({
        path,
        content: readFileSync(join(root, "public", path.slice(1))),
      }));
      const manifest = buildPwaAssetManifest([...bundleAssets, ...fixedAssets]);
      this.emitFile({
        type: "asset",
        fileName: "pwa-assets.json",
        source: JSON.stringify(manifest) + "\n",
      });
    },
    writeBundle(options, bundle) {
      if (typeof options.dir !== "string") throw new Error("PWA asset output requires a directory");
      const outputDir = resolve(options.dir);
      const bundleAssets: PwaAssetContent[] = Object.values(bundle)
        .filter((entry) => entry.fileName.endsWith(".js") || entry.fileName.endsWith(".css"))
        .map((entry) => ({
          path: `/${entry.fileName}`,
          content: readFileSync(join(outputDir, entry.fileName)),
        }));
      const fixedAssets: PwaAssetContent[] = FIXED_ASSETS.map((path) => ({
        path,
        content: readFileSync(join(outputDir, path.slice(1))),
      }));
      const inputs = [...bundleAssets, ...fixedAssets];
      const manifest = buildPwaAssetManifest(inputs);
      writeFileSync(join(outputDir, "pwa-assets.json"), JSON.stringify(manifest) + "\n", { flag: "w" });
      bindServiceWorker(outputDir, manifest, inputs, workerVersion);
    },
  };
}
