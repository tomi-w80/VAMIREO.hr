import { useUnitOptions } from "../../api/hooks";
import type { Employee } from "../../api/types";
import { unitLabel } from "../../components/format";
import { Field, SelectField, fieldError } from "../../components/ui";
import { orNull, useLocationOptions } from "./common";

export interface EmployeeForm {
  personnel_number: string;
  salutation: string;
  first_name: string;
  last_name: string;
  email: string;
  street: string;
  postal_code: string;
  city: string;
  org_unit_id: string;
  location_id: string;
  employment_start: string;
  employment_end: string;
}

export const emptyEmployee: EmployeeForm = {
  personnel_number: "",
  salutation: "",
  first_name: "",
  last_name: "",
  email: "",
  street: "",
  postal_code: "",
  city: "",
  org_unit_id: "",
  location_id: "",
  employment_start: "",
  employment_end: "",
};

export const fromEmployee = (e: Employee): EmployeeForm => ({
  personnel_number: e.personnel_number,
  salutation: e.salutation ?? "",
  first_name: e.first_name,
  last_name: e.last_name,
  email: e.email ?? "",
  street: e.street ?? "",
  postal_code: e.postal_code ?? "",
  city: e.city ?? "",
  org_unit_id: e.org_unit_id ?? "",
  location_id: e.location_id ?? "",
  employment_start: e.employment_start ?? "",
  employment_end: e.employment_end ?? "",
});

export const toBody = (f: EmployeeForm) => ({
  personnel_number: f.personnel_number.trim(),
  first_name: f.first_name.trim(),
  last_name: f.last_name.trim(),
  salutation: orNull(f.salutation),
  email: orNull(f.email),
  street: orNull(f.street),
  postal_code: orNull(f.postal_code),
  city: orNull(f.city),
  org_unit_id: orNull(f.org_unit_id),
  location_id: orNull(f.location_id),
  employment_start: orNull(f.employment_start),
  employment_end: orNull(f.employment_end),
});

export function EmployeeFields({
  f,
  setF,
  error,
}: {
  f: EmployeeForm;
  setF: (f: EmployeeForm) => void;
  error: unknown;
}) {
  const units = useUnitOptions();
  const locations = useLocationOptions();
  const text = (k: keyof EmployeeForm) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setF({ ...f, [k]: e.target.value });
  const err = (k: string) => fieldError(error, k);
  return (
    <div className="grid grid-2">
      <Field
        label="Personalnummer"
        value={f.personnel_number}
        onChange={text("personnel_number")}
        required
        maxLength={50}
        error={err("personnel_number")}
      />
      <Field
        label="Anrede"
        value={f.salutation}
        onChange={text("salutation")}
        maxLength={50}
        error={err("salutation")}
      />
      <Field
        label="Vorname"
        value={f.first_name}
        onChange={text("first_name")}
        required
        maxLength={200}
        error={err("first_name")}
      />
      <Field
        label="Nachname"
        value={f.last_name}
        onChange={text("last_name")}
        required
        maxLength={200}
        error={err("last_name")}
      />
      <Field
        label="Dienstliche E-Mail"
        type="email"
        value={f.email}
        onChange={text("email")}
        error={err("email")}
        hint="Für Einladungen; sonst Postanschrift angeben"
      />
      <Field label="Straße und Hausnummer" value={f.street} onChange={text("street")} error={err("street")} />
      <Field label="PLZ" value={f.postal_code} onChange={text("postal_code")} error={err("postal_code")} />
      <Field label="Ort" value={f.city} onChange={text("city")} error={err("city")} />
      <SelectField
        label="Organisationseinheit"
        value={f.org_unit_id}
        onChange={(v) => setF({ ...f, org_unit_id: v })}
        error={err("org_unit_id")}
        options={[
          { value: "", label: "Nicht zugeordnet" },
          ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
        ]}
      />
      <SelectField
        label="Standort"
        value={f.location_id}
        onChange={(v) => setF({ ...f, location_id: v })}
        error={err("location_id")}
        options={[
          { value: "", label: "Nicht zugeordnet" },
          ...(locations.data ?? []).map((l) => ({ value: l.id, label: l.name })),
        ]}
      />
      <Field
        label="Beschäftigungsbeginn"
        type="date"
        value={f.employment_start}
        onChange={text("employment_start")}
        error={err("employment_start")}
      />
      <Field
        label="Beschäftigungsende"
        type="date"
        value={f.employment_end}
        onChange={text("employment_end")}
        error={err("employment_end")}
      />
    </div>
  );
}
