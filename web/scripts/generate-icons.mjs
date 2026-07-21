import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { deflateSync } from "node:zlib";

const CRC_TABLE = Array.from({ length: 256 }, (_, value) => {
  let current = value;
  for (let bit = 0; bit < 8; bit += 1) {
    current = (current & 1) === 1 ? 0xedb88320 ^ (current >>> 1) : current >>> 1;
  }
  return current >>> 0;
});

function crc32(bytes) {
  let crc = 0xffffffff;
  for (const byte of bytes) crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const name = Buffer.from(type, "ascii");
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length);
  const checksum = Buffer.alloc(4);
  checksum.writeUInt32BE(crc32(Buffer.concat([name, data])));
  return Buffer.concat([length, name, data, checksum]);
}

function colorAt(size, x, y) {
  const insideCard = x >= size * 0.18 && x < size * 0.82 && y >= size * 0.14 && y < size * 0.86;
  if (!insideCard) return [11, 31, 51, 255];
  const line = [0.34, 0.5, 0.66].some((center) => (
    y >= size * (center - 0.035)
    && y < size * (center + 0.035)
    && x >= size * 0.29
    && x < size * 0.71
  ));
  if (line) return [255, 196, 61, 255];
  return [31, 157, 139, 255];
}

function makePng(size) {
  const stride = size * 4 + 1;
  const pixels = Buffer.alloc(stride * size);
  for (let y = 0; y < size; y += 1) {
    const row = y * stride;
    pixels[row] = 0;
    for (let x = 0; x < size; x += 1) {
      const offset = row + 1 + x * 4;
      const color = colorAt(size, x, y);
      pixels[offset] = color[0];
      pixels[offset + 1] = color[1];
      pixels[offset + 2] = color[2];
      pixels[offset + 3] = color[3];
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8;
  ihdr[9] = 6;
  return Buffer.concat([
    Buffer.from("89504e470d0a1a0a", "hex"),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(pixels, { level: 9 })),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

const outputDirectory = (process.argv[2] ?? fileURLToPath(new URL("../public/icons/", import.meta.url))).replace(/[\\/]$/, "");
mkdirSync(outputDirectory, { recursive: true });
for (const size of [192, 512]) {
  writeFileSync(`${outputDirectory}/icon-${size}.png`, makePng(size));
}
