import { useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { SystemSettings } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { Logo } from "../../components/Logo";
import { Alert, ErrorAlert, Field, fieldError, useConfirm } from "../../components/ui";

/** Logos unter sys → Organisation. Gleiche Berechtigung wie bisher. */
export function LogoSection() {
  const { can } = useAuth();
  const s = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<SystemSettings>("/admin/settings"),
    enabled: can("system.settings.manage"),
  });
  if (!can("system.settings.manage") || !s.data) return null;
  return (
    <>
      <AddressCard key={s.data.version} settings={s.data} />
      <LogoCard custom={s.data.logo_custom} />
    </>
  );
}

const ADDRESS_FIELDS = [
  ["organization_name", "Name"],
  ["organization_short_name", "Kurzname"],
  ["organization_street", "Straße und Hausnummer"],
  ["organization_postal_code", "Postleitzahl"],
  ["organization_city", "Ort"],
  ["organization_phone", "Telefon"],
  ["organization_email", "E-Mail"],
  ["organization_website", "Website"],
] as const;
type AddressKey = (typeof ADDRESS_FIELDS)[number][0];

/** Stammdaten der Organisation (TA-O01): Absenderzeile der Schreiben, Kopfzeile, E-Mails. */
function AddressCard({ settings }: { settings: SystemSettings }) {
  const { refresh } = useAuth();
  const [f, setF] = useState<Record<AddressKey, string>>(
    Object.fromEntries(ADDRESS_FIELDS.map(([k]) => [k, settings[k]])) as Record<AddressKey, string>,
  );
  const [saved, setSaved] = useState(false);
  const save = useAction((body: object) => api.put("/admin/settings", body), [["settings"]]);
  return (
    <section className="card">
      <h2>Organisation</h2>
      <p className="muted">Erscheint in der Kopfzeile, in E-Mails und als Absenderzeile der PDF-Schreiben.</p>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setSaved(false);
          const ok = await save.mutateAsync({ version: settings.version, values: f }).then(
            () => true,
            () => false,
          );
          if (ok) {
            setSaved(true);
            void refresh();
          }
        }}
      >
        <ErrorAlert error={save.error} />
        {saved && <Alert kind="ok">Gespeichert.</Alert>}
        <div className="grid grid-2">
          {ADDRESS_FIELDS.map(([key, label]) => (
            <Field
              key={key}
              label={label}
              value={f[key]}
              required={key === "organization_name"}
              error={fieldError(save.error, key)}
              onChange={(e) => setF({ ...f, [key]: e.target.value })}
            />
          ))}
        </div>
        <div className="row end">
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </section>
  );
}

function LogoCard({ custom }: { custom: boolean }) {
  const { refresh } = useAuth();
  const input = useRef<HTMLInputElement>(null);
  const { confirm, element } = useConfirm();
  const [msg, setMsg] = useState<string | null>(null);
  const upload = useAction(
    (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.put("/admin/settings/logo", fd);
    },
    [["settings"]],
  );
  const reset = useAction(() => api.del("/admin/settings/logo"), [["settings"]]);
  const reload = () => {
    void refresh();
    window.location.reload();
  };
  return (
    <section className="card">
      {element}
      <h2>Logo der Anwendung</h2>
      <p className="muted">
        Standardmäßig wird das Original-Logo von VAMIREO.hr unverändert angezeigt. Ein eigenes Logo (PNG, JPG
        oder WEBP, höchstens 1 MB) ersetzt es in der gesamten Anwendung.
      </p>
      {msg && <Alert kind="ok">{msg}</Alert>}
      <ErrorAlert error={upload.error ?? reset.error} />
      <div style={{ width: 280, height: 64, marginBottom: 16 }}>
        <Logo />
      </div>
      <div className="row">
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          id="logo-file"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (
              file &&
              (await upload.mutateAsync(file).then(
                () => true,
                () => false,
              ))
            ) {
              setMsg("Logo übernommen.");
              reload();
            }
            e.target.value = "";
          }}
        />
        <label htmlFor="logo-file" className="btn">
          Eigenes Logo hochladen
        </label>
        {custom && (
          <button
            className="btn"
            onClick={async () => {
              if (await confirm("Eigenes Logo entfernen und das Original-Logo verwenden?"))
                if (
                  await reset.mutateAsync(undefined).then(
                    () => true,
                    () => false,
                  )
                )
                  reload();
            }}
          >
            Original-Logo wiederherstellen
          </button>
        )}
      </div>
    </section>
  );
}
