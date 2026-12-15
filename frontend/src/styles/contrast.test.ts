import { describe, expect, it } from "vitest";
import css from "./app.css?raw";

// Technische Anforderungen VAMIREO TA-F02: Schrift auf der Navigationsfarbe ≥ 4,5:1, Symbole,
// Fokusrahmen und Markierung der aktiven Seite ≥ 3:1. Die Navigationsfarben gelten im hellen und im
// dunklen Modus gleichermaßen (eine Palette, unabhängig vom Farbschema).

function variable(name: string): string {
  const match = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`).exec(css);
  if (!match?.[1]) throw new Error(`Variable --${name} fehlt`);
  return match[1];
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

describe("Navigationsfarbe „Pflaume“", () => {
  const backgrounds = ["shell-nav", "shell-nav-hover", "shell-nav-active", "shell-tab-active"];
  it("Schrift mindestens 4,5:1 auf allen Navigationsflächen", () => {
    for (const bg of backgrounds)
      expect(contrast(variable("shell-text"), variable(bg))).toBeGreaterThanOrEqual(4.5);
    for (const bg of ["shell-nav", "shell-nav-hover"])
      expect(contrast(variable("shell-muted"), variable(bg))).toBeGreaterThanOrEqual(4.5);
  });
  it("Akzent (aktive Seite, Fokus) mindestens 3:1", () => {
    for (const bg of backgrounds)
      expect(contrast(variable("shell-accent"), variable(bg))).toBeGreaterThanOrEqual(3);
  });
  it("berechnet Kontraste nach WCAG", () => {
    expect(contrast("#ffffff", "#000000")).toBeCloseTo(21, 5);
    expect(contrast("#ffffff", "#3b2455")).toBeCloseTo(13.38, 1);
  });
});
