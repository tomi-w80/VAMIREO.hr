import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { AppLinkSetting, SystemSettings } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { formatDateTime } from "../../components/format";
import { Alert, ErrorAlert, Field, Loading, fieldError } from "../../components/ui";

export function SettingsPage() {
  // Der Speicherhinweis liegt hier, nicht im Formular: Nach dem Speichern wird das Formular mit der
  // neuen Version neu aufgebaut (key), und sein eigener Zustand ginge dabei verloren.
  const [saved, setSaved] = useState(false);
  const s = useQuery({ queryKey: ["settings"], queryFn: () => api.get<SystemSettings>("/admin/settings") });
  if (s.isLoading) return <Loading />;
  if (!s.data) return <ErrorAlert error={s.error} />;
  return (
    <>
      <div className="page-head">
        <h1>Einstellungen</h1>
      </div>
      <SettingsForm key={s.data.version} s={s.data} saved={saved} setSaved={setSaved} />
      <p className="muted">
        Das Logo der Anwendung laden Sie unter <strong>sys → Organisation</strong> hoch.
      </p>
    </>
  );
}

function SettingsForm({
  s,
  saved,
  setSaved,
}: {
  s: SystemSettings;
  saved: boolean;
  setSaved: (v: boolean) => void;
}) {
  const { refresh } = useAuth();
  const [f, setF] = useState(s);
  const save = useAction((body: object) => api.put("/admin/settings", body), [["settings"]]);
  const num = (k: keyof SystemSettings) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setF({ ...f, [k]: Number(e.target.value) });
    setSaved(false);
  };
  const setLink = (i: number, link: AppLinkSetting) => {
    setF({ ...f, app_links: f.app_links.map((l, j) => (j === i ? link : l)) });
    setSaved(false);
  };
  const text = (k: keyof SystemSettings) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setF({ ...f, [k]: e.target.value });
    setSaved(false);
  };
  const err = (k: string) => fieldError(save.error, k);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const { logo_custom: _l, release_notification: _r, version, ...values } = f;
    void _l;
    void _r;
    if (
      await save
        .mutateAsync({
          version,
          values: { ...values, app_links: values.app_links.filter((l) => l.name.trim()) },
        })
        .then(
          () => true,
          () => false,
        )
    ) {
      setSaved(true);
      document.documentElement.style.setProperty("--brand-override", f.branding_primary_color);
      void refresh(); // Kopfzeile (Unternehmensname) und App-Umschalter aktualisieren
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      {saved && <Alert kind="ok">Gespeichert. Die Einstellungen gelten ab sofort.</Alert>}
      <ErrorAlert error={save.error} />
      <fieldset>
        <legend>Sitzungen</legend>
        <div className="grid grid-2">
          <Field
            label="Abmeldung nach Inaktivität (Minuten)"
            type="number"
            value={f.session_idle_minutes}
            onChange={num("session_idle_minutes")}
            error={err("session_idle_minutes")}
            hint="5 bis 480"
          />
          <Field
            label="Maximale Sitzungsdauer (Stunden)"
            type="number"
            value={f.session_absolute_hours}
            onChange={num("session_absolute_hours")}
            error={err("session_absolute_hours")}
            hint="1 bis 24"
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>Anmeldeschutz</legend>
        <p className="muted">
          Konten mit Administrationsrechten sind immer lokale Konten und melden sich immer mit
          Zwei-Faktor-Anmeldung an. Das lässt sich nicht abschalten.
        </p>
        <div className="grid grid-2">
          <Field
            label="Sperre lokaler Konten nach Fehlversuchen"
            type="number"
            value={f.local_lockout_threshold}
            onChange={num("local_lockout_threshold")}
            error={err("local_lockout_threshold")}
          />
          <Field
            label="Sperrdauer (Minuten)"
            type="number"
            value={f.local_lockout_minutes}
            onChange={num("local_lockout_minutes")}
            error={err("local_lockout_minutes")}
          />
          <Field
            label="Anmeldeversuche je IP-Adresse (15 Minuten)"
            type="number"
            value={f.login_rate_limit_per_ip}
            onChange={num("login_rate_limit_per_ip")}
            error={err("login_rate_limit_per_ip")}
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>Anwendung</legend>
        <div className="grid grid-2">
          <Field
            label="Öffentliche Adresse der Anwendung"
            type="url"
            value={f.app_base_url}
            onChange={text("app_base_url")}
            error={err("app_base_url")}
            hint="z. B. https://hr.example.org – für Links in E-Mails"
          />
          {!f.app_base_url.trim() && (
            <Alert kind="warn">
              Ohne öffentliche Adresse wird die wöchentliche Wiedervorlage ohne Link versendet; Hinweise
              erscheinen weiterhin in der Anwendung. QR-Codes in Schreiben können dann nur mit dem Scanner in
              der Anwendung gelesen werden, nicht mit der Kamera-App des Telefons.
            </Alert>
          )}
          <Field
            label="Gültigkeit der QR-Codes (Tage nach dem Termin)"
            type="number"
            min={7}
            max={730}
            value={f.qr_validity_days}
            onChange={num("qr_validity_days")}
            error={err("qr_validity_days")}
            hint="Danach ist keine Quittierung über den Code mehr möglich; die Suche über die Referenz bleibt."
          />
          <Field
            label="Name des Unternehmens"
            value={f.organization_name}
            onChange={text("organization_name")}
            error={err("organization_name")}
            hint="Platzhalter {{unternehmen}} in E-Mails"
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>VAMIREO-Anwendungen</legend>
        <p className="muted">
          Querverweise in der Seitennavigation. Ein Eintrag erscheint nur mit Adresse (https://).
        </p>
        {f.app_links.map((link, i) => (
          <div className="row" key={i} style={{ alignItems: "end" }}>
            <Field
              label="Name"
              value={link.name}
              onChange={(e) => setLink(i, { ...link, name: e.target.value })}
              maxLength={60}
            />
            <Field
              label="Adresse"
              type="url"
              value={link.url}
              onChange={(e) => setLink(i, { ...link, url: e.target.value })}
              maxLength={200}
            />
            <Field
              label="Reihenfolge"
              type="number"
              min={0}
              max={999}
              value={link.order}
              onChange={(e) => setLink(i, { ...link, order: Number(e.target.value) })}
            />
            <button
              type="button"
              className="btn"
              onClick={() => setF({ ...f, app_links: f.app_links.filter((_, j) => j !== i) })}
            >
              Entfernen
            </button>
          </div>
        ))}
        {err("app_links") && <p className="error">{err("app_links")}</p>}
        <button
          type="button"
          className="btn subtle"
          onClick={() =>
            setF({ ...f, app_links: [...f.app_links, { name: "", url: "", order: f.app_links.length * 10 }] })
          }
        >
          Anwendung hinzufügen
        </button>
      </fieldset>
      <fieldset>
        <legend>Erinnerungen und Benachrichtigungen</legend>
        <label className="check">
          <input
            type="checkbox"
            checked={f.reminder_digest_enabled}
            onChange={(e) => {
              setF({ ...f, reminder_digest_enabled: e.target.checked });
              setSaved(false);
            }}
          />
          <span>
            Wöchentliche Wiedervorlage per E-Mail an die Personalabteilung (montags, nur Anzahlen – keine
            Namen)
          </span>
        </label>
        <div className="grid grid-2">
          <Field
            label="Gelesene Benachrichtigungen löschen nach (Tagen)"
            type="number"
            min={7}
            max={730}
            value={f.notification_retention_days}
            onChange={num("notification_retention_days")}
            error={err("notification_retention_days")}
          />
          <Field
            label="Aufbewahrung des Audit-Protokolls (Monate)"
            type="number"
            min={6}
            max={120}
            value={f.audit_retention_months}
            onChange={num("audit_retention_months")}
            error={err("audit_retention_months")}
            hint="Ältere Einträge entfernt das Betriebskommando purge-audit-log (siehe Administrationshandbuch)."
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>Update-Mitteilungen</legend>
        <label className="check">
          <input
            type="checkbox"
            checked={f.release_mail_enabled}
            aria-describedby="release-mail-hint"
            onChange={(e) => {
              setF({ ...f, release_mail_enabled: e.target.checked });
              setSaved(false);
            }}
          />
          <span>Alle Mitarbeitenden bei einer neuen Version per E-Mail informieren</span>
        </label>
        <p className="hint" id="release-mail-hint">
          Einmal je Version an alle aktiven Benutzerkonten mit E-Mail-Adresse, Inhalt wie unter Software-Info.
          Versendet wird erst, wenn der E-Mail-Versand eingerichtet und aktiv ist.
        </p>
        <p>
          {f.release_notification
            ? `Zuletzt gemeldet: Version ${f.release_notification.version} am ${formatDateTime(f.release_notification.notified_at)} an ${f.release_notification.recipients} ${f.release_notification.recipients === 1 ? "Person" : "Personen"}.`
            : "Bisher wurde keine Version gemeldet."}
        </p>
      </fieldset>
      <fieldset>
        <legend>Erscheinungsbild</legend>
        <div className="field">
          <label htmlFor="color">Akzentfarbe</label>
          <div className="row">
            <input
              id="color"
              type="color"
              value={f.branding_primary_color}
              onChange={(e) => {
                setF({ ...f, branding_primary_color: e.target.value });
                setSaved(false);
              }}
            />
            <code>{f.branding_primary_color}</code>
          </div>
        </div>
      </fieldset>
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Speichern
      </button>
    </form>
  );
}
