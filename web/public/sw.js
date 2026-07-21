"use strict";

const ASSET_MANIFEST_PATH = "/pwa-assets.json";
const STATIC_CACHE_PREFIX = "ppl-static-";
const STATIC_CACHE_PATTERN = /^ppl-static-[0-9a-f]{16}$/;
const EXPECTED_CACHE_NAME = "__PWA_CACHE_NAME__";
const EXPECTED_ASSET_DIGESTS_JSON = "__PWA_ASSET_DIGESTS__";
const EXPECTED_WORKER_VERSION = "__PWA_WORKER_VERSION__";
const REQUIRED_STATIC_ASSETS = [
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/manifest.webmanifest",
  "/offline.html",
];

let manifestPromise = null;
let expectedAssetDigestsValue = null;

function invalidManifest() {
  throw new Error("invalid PWA asset manifest");
}

function expectedAssetDigests() {
  if (expectedAssetDigestsValue !== null) return expectedAssetDigestsValue;
  let value;
  try {
    value = JSON.parse(EXPECTED_ASSET_DIGESTS_JSON);
  } catch {
    invalidManifest();
  }
  if (typeof value !== "object" || value === null || Array.isArray(value)) invalidManifest();
  const keys = Object.keys(value).sort();
  if (
    keys.length === 0
    || keys.some((path) => validatedAssetPath(path) !== path || typeof value[path] !== "string" || !/^[0-9a-f]{64}$/.test(value[path]))
  ) invalidManifest();
  expectedAssetDigestsValue = value;
  return value;
}

function validatedAssetPath(value) {
  if (typeof value !== "string" || !value.startsWith("/") || value.startsWith("//") || value.includes("\\")) {
    invalidManifest();
  }
  let parsed;
  let decodedPath;
  try {
    parsed = new URL(value, self.location.origin);
    decodedPath = decodeURIComponent(parsed.pathname);
  } catch {
    invalidManifest();
  }
  const segments = decodedPath.split("/");
  const fixed = REQUIRED_STATIC_ASSETS.includes(decodedPath);
  if (
    parsed.origin !== self.location.origin
    || parsed.pathname !== value
    || parsed.search !== ""
    || parsed.hash !== ""
    || segments.some((segment) => segment === "." || segment === "..")
    || /(^|\/)(rest|auth|rpc)(\/|$)/i.test(decodedPath)
    || (!fixed && !/^\/assets\/[A-Za-z0-9._-]+\.(?:js|css)$/.test(decodedPath))
  ) {
    invalidManifest();
  }
  return decodedPath;
}

async function validateAssetManifest(value) {
  if (typeof value !== "object" || value === null || Array.isArray(value)) invalidManifest();
  const keys = Object.keys(value).sort();
  if (JSON.stringify(keys) !== JSON.stringify(["assets", "cache_name", "schema_version"])) invalidManifest();
  if (
    value.schema_version !== 1
    || typeof value.cache_name !== "string"
    || !STATIC_CACHE_PATTERN.test(value.cache_name)
    || value.cache_name !== EXPECTED_CACHE_NAME
    || !Array.isArray(value.assets)
  ) {
    invalidManifest();
  }
  const assets = value.assets.map(validatedAssetPath);
  if (
    assets.length === 0
    || JSON.stringify(assets) !== JSON.stringify([...new Set(assets)].sort())
    || REQUIRED_STATIC_ASSETS.some((asset) => !assets.includes(asset))
    || !assets.some((asset) => /^\/assets\/.+\.js$/.test(asset))
    || !assets.some((asset) => /^\/assets\/.+\.css$/.test(asset))
    || JSON.stringify(assets) !== JSON.stringify(Object.keys(expectedAssetDigests()).sort())
  ) {
    invalidManifest();
  }
  return { schema_version: 1, cache_name: value.cache_name, assets };
}

function responseHasExpectedContentType(path, response) {
  const raw = response.headers?.get?.("content-type");
  if (typeof raw !== "string") return false;
  const contentType = raw.split(";", 1)[0].trim().toLowerCase();
  if (path.endsWith(".js")) return contentType === "text/javascript" || contentType === "application/javascript";
  if (path.endsWith(".css")) return contentType === "text/css";
  if (path.endsWith(".png")) return contentType === "image/png";
  if (path.endsWith(".webmanifest")) return contentType === "application/manifest+json" || contentType === "application/json";
  if (path.endsWith(".html")) return contentType === "text/html";
  if (path.endsWith(".json")) return contentType === "application/json";
  return false;
}

async function sha256Hex(bytes) {
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

async function contentBoundCacheName(assets, responseForPath) {
  const expected = expectedAssetDigests();
  let canonical = "";
  for (const path of assets) {
    const response = await responseForPath(path);
    if (!response || !responseHasExpectedContentType(path, response)) {
      throw new Error("invalid PWA cached response");
    }
    const contentDigest = await sha256Hex(await response.clone().arrayBuffer());
    if (contentDigest !== expected[path]) throw new Error("PWA cache content mismatch");
    canonical += `${path}\0${contentDigest}\n`;
  }
  const digest = (await sha256Hex(new TextEncoder().encode(canonical))).slice(0, 16);
  return `ppl-static-${digest}`;
}

async function verifiedCachedResponse(cache, path) {
  const response = await cache.match(path);
  if (!response || !responseHasExpectedContentType(path, response)) throw new Error("invalid PWA cached response");
  const digest = await sha256Hex(await response.clone().arrayBuffer());
  if (digest !== expectedAssetDigests()[path]) throw new Error("PWA cache content mismatch");
  return response;
}

async function fetchAssetManifest() {
  const response = await fetch(ASSET_MANIFEST_PATH, {
    cache: "no-store",
    credentials: "same-origin",
  });
  const responseUrl = new URL(response.url || ASSET_MANIFEST_PATH, self.location.origin);
  if (
    !response.ok
    || response.redirected
    || response.type === "opaque"
    || responseUrl.origin !== self.location.origin
    || responseUrl.pathname !== ASSET_MANIFEST_PATH
    || !responseHasExpectedContentType(ASSET_MANIFEST_PATH, response)
  ) {
    invalidManifest();
  }
  return validateAssetManifest(await response.json());
}

function expectedWorkerVersion() {
  if (!/^[0-9a-f]{64}$/.test(EXPECTED_WORKER_VERSION)) throw new Error("invalid PWA worker version");
  return EXPECTED_WORKER_VERSION;
}

async function recoverAssetManifestFromCaches() {
  const names = (await caches.keys()).filter((name) => STATIC_CACHE_PATTERN.test(name)).sort();
  if (!names.includes(EXPECTED_CACHE_NAME)) throw new Error("invalid PWA cache state");
  const cache = await caches.open(EXPECTED_CACHE_NAME);
  const requests = await cache.keys();
  const assets = requests.map((request) => {
    const url = new URL(request.url, self.location.origin);
    if (url.origin !== self.location.origin || (request.method !== undefined && request.method !== "GET")) {
      throw new Error("invalid PWA cache state");
    }
    return validatedAssetPath(url.pathname + url.search + url.hash);
  }).sort();
  const descriptor = await validateAssetManifest({ schema_version: 1, cache_name: EXPECTED_CACHE_NAME, assets });
  const calculated = await contentBoundCacheName(descriptor.assets, (path) => cache.match(path));
  if (calculated !== descriptor.cache_name) throw new Error("invalid PWA cache state");
  return descriptor;
}

function currentAssetManifest() {
  if (manifestPromise === null) {
    manifestPromise = recoverAssetManifestFromCaches()
      .catch((error) => {
        manifestPromise = null;
        throw error;
      });
  }
  return manifestPromise;
}

function classifyRequest(request) {
  if (request.method !== "GET") return "bypass";
  let url;
  try {
    url = new URL(request.url, self.location.origin);
  } catch {
    return "bypass";
  }
  let decodedPath;
  try {
    decodedPath = decodeURIComponent(url.pathname);
  } catch {
    return "bypass";
  }
  if (url.origin !== self.location.origin || /(^|\/)(rest|auth|rpc)(\/|$)/i.test(decodedPath)) return "bypass";
  if (request.mode === "navigate") return "navigation";
  try {
    validatedAssetPath(url.pathname + url.search + url.hash);
    return "static";
  } catch {
    return "bypass";
  }
}

async function cacheInstallAssets() {
  const manifest = await fetchAssetManifest();
  const responses = new Map();
  for (const asset of manifest.assets) {
    const response = await fetch(asset, { cache: "reload", credentials: "same-origin" });
    const responseUrl = new URL(response.url || asset, self.location.origin);
    if (
      !response.ok
      || response.redirected
      || response.type === "opaque"
      || responseUrl.origin !== self.location.origin
      || responseUrl.pathname !== asset
      || !responseHasExpectedContentType(asset, response)
    ) {
      throw new Error("invalid PWA asset response");
    }
    responses.set(asset, response);
  }
  const calculated = await contentBoundCacheName(manifest.assets, (path) => responses.get(path));
  if (calculated !== manifest.cache_name) throw new Error("PWA cache content mismatch");
  const cache = await caches.open(manifest.cache_name);
  try {
    for (const asset of manifest.assets) await cache.put(asset, responses.get(asset));
  } catch (error) {
    await caches.delete(manifest.cache_name);
    throw error;
  }
  manifestPromise = Promise.resolve(manifest);
}

async function activateStaticCache() {
  manifestPromise = null;
  const manifest = await recoverAssetManifestFromCaches();
  manifestPromise = Promise.resolve(manifest);
  const names = await caches.keys();
  await Promise.all(names.map((name) => (
    name.startsWith(STATIC_CACHE_PREFIX) && name !== manifest.cache_name
      ? caches.delete(name)
      : Promise.resolve(false)
  )));
  await self.clients.claim();
}

async function networkFirstNavigation(request) {
  try {
    return await fetch(request);
  } catch {
    try {
      const url = new URL(request.url, self.location.origin);
      if (
        url.origin !== self.location.origin
        || url.pathname !== "/offline.html"
        || url.search !== ""
        || url.hash !== ""
      ) {
        return Response.redirect(new URL("/offline.html", self.location.origin).href, 302);
      }
      const manifest = await currentAssetManifest();
      const fallback = await verifiedCachedResponse(await caches.open(manifest.cache_name), "/offline.html");
      return fallback;
    } catch {
      return Response.error();
    }
  }
}

async function staticAssetResponse(request) {
  try {
    const manifest = await currentAssetManifest();
    const path = new URL(request.url, self.location.origin).pathname;
    if (!manifest.assets.includes(path)) return fetch(request);
    return await verifiedCachedResponse(await caches.open(manifest.cache_name), path);
  } catch {
    return fetch(request);
  }
}

self.addEventListener("install", (event) => {
  event.waitUntil(cacheInstallAssets());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(activateStaticCache());
});

self.addEventListener("fetch", (event) => {
  const classification = classifyRequest(event.request);
  if (classification === "navigation") {
    event.respondWith(networkFirstNavigation(event.request));
  } else if (classification === "static") {
    event.respondWith(staticAssetResponse(event.request));
  }
});
