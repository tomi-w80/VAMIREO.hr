import { mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";

// Simulierte Kamera für den QR-Scanner (Chromium --use-file-for-fake-video-capture).
// Das Bild zeigt den festen Vorschau-Code „VAMIREO-HR-VORSCHAU“ (QR Version 1, Fehlerkorrektur M) –
// derselbe Inhalt, den Testvorschauen tragen. Er kann nie quittieren. Kein personenbezogener Inhalt.
const MATRIX = [
  "111111100101101111111",
  "100000101011101000001",
  "101110100111101011101",
  "101110100101001011101",
  "101110101010101011101",
  "100000100011001000001",
  "111111101010101111111",
  "000000000111000000000",
  "101010100010100010010",
  "011000010111011110000",
  "111010100000000101010",
  "110110010110111100101",
  "010000111111111000011",
  "000000001100110001000",
  "111111100111111011110",
  "100000100111000011000",
  "101110101110101001000",
  "101110100110101101010",
  "101110101100100011001",
  "100000100001000010011",
  "111111101001010010001",
];

/** Schreibt eine Y4M-Datei (640 × 480, ein Bild, wird von Chromium in Schleife abgespielt). */
export function writeFakeCamera(path: string): string {
  const W = 640;
  const H = 480;
  const module = 14;
  const size = (MATRIX.length + 8) * module; // 4 Module Ruhezone je Seite
  const x0 = Math.floor((W - size) / 2);
  const y0 = Math.floor((H - size) / 2);
  const y = Buffer.alloc(W * H, 200); // hellgrauer Hintergrund
  for (let row = 0; row < size; row++)
    for (let col = 0; col < size; col++) {
      const r = Math.floor(row / module) - 4;
      const c = Math.floor(col / module) - 4;
      const dark =
        r >= 0 &&
        c >= 0 &&
        r < MATRIX.length &&
        c < MATRIX.length &&
        MATRIX[r]![c] === "1";
      y[(y0 + row) * W + x0 + col] = dark ? 16 : 235;
    }
  const chroma = Buffer.alloc((W / 2) * (H / 2) * 2, 128);
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(
    path,
    Buffer.concat([
      Buffer.from(`YUV4MPEG2 W${W} H${H} F10:1 Ip A1:1 C420jpeg\nFRAME\n`),
      y,
      chroma,
    ]),
  );
  return path;
}
