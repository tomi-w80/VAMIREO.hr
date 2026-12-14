// Auswertung gescannter QR-Inhalte (Pflichtenheft §7.2). Der Code enthält nur eine zufällige Kennung;
// Person und Anlässe liefert ausschließlich der Server nach Anmeldung und Berechtigungsprüfung.

/** Fester Inhalt in Testvorschauen – führt nie zu einer Quittierung (§7.2 Nr. 8). */
export const PREVIEW_PAYLOAD = "VAMIREO-HR-VORSCHAU";
const TOKEN = /^[A-Z2-7]{26}$/;

export type ScanResult = { kind: "token"; token: string } | { kind: "preview" } | { kind: "foreign" };

/** Erkennt Link (…/app/q/KENNUNG) oder App-Format (VHR1:KENNUNG). Alles andere ist kein VAMIREO-Code. */
export function parseQr(raw: string): ScanResult {
  const text = raw.trim();
  if (text === PREVIEW_PAYLOAD) return { kind: "preview" };
  if (text.startsWith("VHR1:")) {
    const token = text.slice(5);
    return TOKEN.test(token) ? { kind: "token", token } : { kind: "foreign" };
  }
  try {
    const url = new URL(text);
    const m = /\/app\/q\/([A-Z2-7]{26})\/?$/.exec(url.pathname);
    // Die Adresse wird nie aufgerufen: nur die Kennung geht an diese Anwendung (z. B. wenn der Code
    // über eine andere Basisadresse erzeugt wurde als die, unter der die App gerade läuft).
    if (m?.[1] && (url.protocol === "https:" || url.protocol === "http:"))
      return { kind: "token", token: m[1] };
  } catch {
    /* kein Link */
  }
  return { kind: "foreign" };
}

/** Referenz eines Schreibens normalisieren (Eingabe von Hand, Groß-/Kleinschreibung egal). */
export function normalizeReference(raw: string): string {
  const compact = raw.replace(/[\s-]/g, "").toUpperCase();
  return compact.length === 8 ? `${compact.slice(0, 4)}-${compact.slice(4)}` : raw.trim().toUpperCase();
}
