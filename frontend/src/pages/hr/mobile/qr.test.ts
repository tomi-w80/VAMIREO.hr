import { describe, expect, it } from "vitest";
import { normalizeReference, parseQr, PREVIEW_PAYLOAD } from "./qr";

const T = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

describe("parseQr", () => {
  it("erkennt Link und App-Format", () => {
    expect(parseQr(`https://hr.example.org/app/q/${T}`)).toEqual({ kind: "token", token: T });
    expect(parseQr(`VHR1:${T}`)).toEqual({ kind: "token", token: T });
  });
  it("Vorschau-Code quittiert nie", () => {
    expect(parseQr(PREVIEW_PAYLOAD)).toEqual({ kind: "preview" });
  });
  it("lehnt fremde oder manipulierte Inhalte ab", () => {
    expect(parseQr("https://example.org/irgendwas").kind).toBe("foreign");
    expect(parseQr(`VHR1:${T.toLowerCase()}`).kind).toBe("foreign");
    expect(parseQr(`javascript:alert(1)//app/q/${T}`).kind).toBe("foreign");
    expect(parseQr("Max Mustermann").kind).toBe("foreign");
  });
  it("normalisiert Referenzen", () => {
    expect(normalizeReference("  k7qf-2mxa ")).toBe("K7QF-2MXA");
    expect(normalizeReference("k7qf 2mxa")).toBe("K7QF-2MXA");
  });
});
