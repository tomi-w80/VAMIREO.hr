import jsQR from "jsqr";
import { useEffect, useRef, useState } from "react";
import { Alert } from "../../../components/ui";

// Native Erkennung, wo vorhanden (Chrome/Android); sonst jsQR im Browser. Kein Dienst außerhalb der App.
interface Detector {
  detect(source: CanvasImageSource): Promise<{ rawValue: string }[]>;
}
type DetectorCtor = new (opts: { formats: string[] }) => Detector;

/**
 * Kamera-Scanner für QR-Codes (§7.2 Nr. 1). Bilder werden nur im Arbeitsspeicher ausgewertet und nie
 * gespeichert oder übertragen; die Kamera wird beim Verlassen sofort freigegeben.
 */
export function Scanner({ onResult }: { onResult: (text: string) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState(false);
  const done = useRef(onResult);
  useEffect(() => {
    done.current = onResult;
  }, [onResult]);

  useEffect(() => {
    let stream: MediaStream | null = null;
    let timer = 0;
    let stopped = false;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    const Native = (window as unknown as { BarcodeDetector?: DetectorCtor }).BarcodeDetector;
    const detector = Native ? new Native({ formats: ["qr_code"] }) : null;

    async function tick() {
      const v = video.current;
      if (stopped || !v || !ctx) return;
      if (v.readyState >= 2 && v.videoWidth > 0) {
        let text: string | null = null;
        try {
          if (detector) text = (await detector.detect(v))[0]?.rawValue ?? null;
        } catch {
          text = null;
        }
        if (!text) {
          const w = Math.min(v.videoWidth, 960);
          const h = Math.round((v.videoHeight * w) / v.videoWidth);
          canvas.width = w;
          canvas.height = h;
          ctx.drawImage(v, 0, 0, w, h);
          const img = ctx.getImageData(0, 0, w, h);
          text = jsQR(img.data, w, h, { inversionAttempts: "dontInvert" })?.data ?? null;
          ctx.clearRect(0, 0, w, h);
        }
        if (text && !stopped) {
          stopped = true;
          stop();
          done.current(text);
          return;
        }
      }
      timer = window.setTimeout(tick, 200);
    }

    function stop() {
      window.clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop());
      stream = null;
      setActive(false);
    }

    (async () => {
      if (!navigator.mediaDevices?.getUserMedia) {
        setError(
          "Dieses Gerät oder dieser Browser stellt keine Kamera bereit. Bitte nutzen Sie die Suche über die Referenz.",
        );
        return;
      }
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" } },
          audio: false,
        });
        if (stopped) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        const v = video.current;
        if (!v) return;
        v.srcObject = stream;
        await v.play().catch(() => undefined);
        setActive(true);
        tick();
      } catch {
        setError(
          "Die Kamera konnte nicht gestartet werden. Bitte erlauben Sie den Kamerazugriff oder nutzen Sie die Suche über die Referenz.",
        );
      }
    })();

    return () => {
      stopped = true;
      stop();
    };
  }, []);

  return (
    <div className="scanner">
      {error ? (
        <Alert kind="warn">{error}</Alert>
      ) : (
        <>
          <video ref={video} className="scanner-video" muted playsInline aria-label="Kamerabild" />
          <p className="small muted" aria-live="polite">
            {active
              ? "Halten Sie den QR-Code des Schreibens in den Rahmen. Bilder werden nicht gespeichert."
              : "Kamera wird gestartet …"}
          </p>
        </>
      )}
    </div>
  );
}
