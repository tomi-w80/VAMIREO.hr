export type SessionStage = "full" | "mfa_required" | "mfa_setup_required" | "password_change_required";

export interface MeUser {
  id: string;
  username: string;
  first_name: string;
  last_name: string;
  display_name: string;
  email: string | null;
  account_type: "local" | "ldap";
  mfa_enabled: boolean;
  must_change_password: boolean;
}
export interface Grant {
  role_key: string;
  role_name: string;
  scope_type: string;
  org_unit_id: string | null;
}
export interface AppLink {
  key: string;
  label: string;
  url: string;
}
export interface Workspace {
  organization_name: string;
  app_links: AppLink[];
  avatar_url: string | null;
}
export interface Me {
  user: MeUser;
  csrf_token: string;
  session_stage: SessionStage;
  permissions: string[];
  grants: Grant[];
  has_business_role: boolean;
  workspace: Workspace | null;
}
export interface Branding {
  product_name: string;
  version: string;
  primary_color: string;
  logo_url: string;
  logo_custom: boolean;
  windows_login?: boolean;
  windows_login_auto?: boolean;
}
export interface Assignment {
  id: string;
  role_id: string;
  role_name: string;
  role_key: string;
  scope_type: string;
  scope_org_unit_id: string | null;
  reason: string | null;
  granted_by: string | null;
  granted_at: string;
  valid_until: string | null;
  revoked_at: string | null;
  admin_rights_ineffective?: boolean;
}
export interface UserListItem {
  id: string;
  username: string;
  first_name: string;
  last_name: string;
  email: string | null;
  account_type: "local" | "ldap";
  is_active: boolean;
  mfa_enabled: boolean;
  last_login_at: string | null;
  role_names: string[];
}
export interface Deputy {
  id: string;
  user_id: string;
  deputy_user_id: string;
  deputy_name: string;
  valid_from: string;
  valid_to: string;
}
export interface Membership {
  id: string;
  org_unit_id: string;
  org_unit_name: string;
  function: string;
}
export interface UserDetail extends UserListItem {
  directory_dn: string | null;
  ldap_last_sync_at: string | null;
  must_change_password: boolean;
  locked_until: string | null;
  created_at: string;
  version: number;
  assignments: Assignment[];
  deputies: Deputy[];
  memberships: Membership[];
}
export interface Permission {
  key: string;
  category: string;
  description: string;
  kind: "system" | "object";
}
export interface Role {
  id: string;
  key: string;
  name: string;
  description: string;
  is_system: boolean;
  version: number;
  permissions: string[];
  active_assignments: number;
}
export interface OrgMember {
  id: string;
  user_id: string;
  user_name: string;
  function: string;
  note: string | null;
}
export interface OrgUnit {
  id: string;
  type: string;
  name: string;
  code: string | null;
  parent_id: string | null;
  escalation_target_user_id: string | null;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
  active: boolean;
  version: number;
  members: OrgMember[];
  missing_responsible: boolean;
}
export interface Option {
  id: string;
  label: string;
}
export interface LdapConfig {
  enabled: boolean;
  mode: "active_directory" | "generic";
  server_hosts: string[];
  port: number;
  security: "ldaps" | "starttls";
  base_dn: string;
  bind_dn: string;
  bind_password_set: boolean;
  user_filter: string;
  access_group_dn: string;
  nested_groups: boolean;
  active_filter: string | null;
  attr_username: string;
  attr_directory_id: string;
  attr_first_name: string;
  attr_last_name: string;
  attr_email: string;
  ca_certificates_pem: string;
  ca_certificates: { subject: string; not_after: string }[];
  revalidate_interval_seconds: number;
  timeout_seconds: number;
  version: number;
  updated_at: string | null;
}
export interface LdapTestResult {
  success: boolean;
  message: string;
  details: Record<string, unknown>;
}
export interface AppLinkSetting {
  name: string;
  url: string;
  order: number;
}
export interface SystemSettings {
  version: number;
  session_idle_minutes: number;
  session_absolute_hours: number;
  local_lockout_threshold: number;
  local_lockout_minutes: number;
  login_rate_limit_per_ip: number;
  branding_primary_color: string;
  app_base_url: string;
  qr_validity_days: number;
  organization_name: string;
  organization_short_name: string;
  organization_street: string;
  organization_postal_code: string;
  organization_city: string;
  organization_phone: string;
  organization_email: string;
  organization_website: string;
  release_mail_enabled: boolean;
  app_links: AppLinkSetting[];
  reminder_digest_enabled: boolean;
  notification_retention_days: number;
  audit_retention_months: number;
  logo_custom: boolean;
  /** Zuletzt per E-Mail gemeldete Version (nur lesend). */
  release_notification: { version: string; notified_at: string; recipients: number } | null;
}
export interface AuditEntry {
  id: number;
  occurred_at: string;
  actor_type: string;
  actor_user_id: string | null;
  actor_name: string | null;
  action: string;
  object_type: string | null;
  object_id: string | null;
  details: Record<string, unknown>;
}
export interface SystemInfo {
  product: string;
  version: string;
  environment: string;
  database: { server_version: string; migration: string };
  redis: { reachable: boolean };
}

export interface UnitOption {
  id: string;
  name: string;
  type: string;
  parent_id: string | null;
  path: string;
}
export interface AppNotification {
  id: string;
  type: string;
  text: string;
  link: string | null;
  read_at: string | null;
  created_at: string;
}

// --------------------------------------------------------------------------- Arbeitsmedizinische Vorsorge

export type MeasureType = "pflicht" | "angebot" | "wunsch" | "freiwillig";
export type Light = "gruen" | "gelb" | "rot" | "grau";

export interface Location {
  id: string;
  name: string;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  active: boolean;
}
export interface ProviderMember {
  id: string;
  user_id: string;
  user_name: string;
  valid_until: string | null;
}
export interface Provider {
  id: string;
  name: string;
  contact_person: string | null;
  phone: string | null;
  email: string | null;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  exam_locations: string[];
  booking_instructions: string | null;
  active: boolean;
  members: ProviderMember[];
}
export interface Measure {
  id: string;
  code: string;
  title: string;
  description: string | null;
  hazard: string;
  type: MeasureType;
  subsequent: boolean;
  is_vaccination_offer: boolean;
  is_health_offer: boolean;
  legal_basis: string | null;
  gbu_reference: string | null;
  lead_months: number;
  second_months: number | null;
  repeat_months: number | null;
  reminder_days: number[];
  provider_id: string | null;
  valid_from: string | null;
  valid_until: string | null;
  status: "entwurf" | "freigegeben" | "deaktiviert";
  revision: number;
  released_at: string | null;
  version: number;
  profile_names: string[];
}
export interface ProfileMeasure {
  measure_id: string;
  code: string;
  title: string;
  type: MeasureType;
  type_override: MeasureType | null;
  second_months: number | null;
  repeat_months: number | null;
  second_months_override: number | null;
  repeat_months_override: number | null;
  measure_status: string;
}
export interface Profile {
  id: string;
  name: string;
  description: string | null;
  gbu_reference: string | null;
  valid_from: string | null;
  valid_until: string | null;
  released: boolean;
  released_at: string | null;
  measures: ProfileMeasure[];
  employee_count: number;
}
export interface SyncResult {
  employees: number;
  created: number;
  updated: number;
  ended: number;
  subsequent: number;
}
export interface Impact {
  employees: number;
  open_cases: number;
}
export interface EmployeeListItem {
  id: string;
  personnel_number: string;
  first_name: string;
  last_name: string;
  org_unit_name: string | null;
  location_name: string | null;
  status: "geplant" | "aktiv" | "ausgeschieden";
  profile_names: string[];
  clarifications: string[];
  worst_light: Light | null;
}
export interface EmployeeProfile {
  id: string;
  profile_id: string;
  profile_name: string;
  valid_from: string | null;
  valid_until: string | null;
  is_primary: boolean;
  active: boolean;
}
export interface Employee extends EmployeeListItem {
  salutation: string | null;
  email: string | null;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  org_unit_id: string | null;
  location_id: string | null;
  employment_start: string | null;
  employment_end: string | null;
  version: number;
  profiles: EmployeeProfile[];
  can_manage: boolean;
  can_read_cases: boolean;
}
export interface ImportRow {
  line: number;
  personnel_number: string | null;
  action: "neu" | "aktualisieren" | "unverändert" | "fehler";
  errors: string[];
  changes: string[];
  profiles_added: string[];
}
export interface ImportResult {
  headers: string[];
  mapping: Record<string, string>;
  fields: Record<string, string>;
  rows: ImportRow[];
  applied: boolean;
  summary: Record<string, number>;
}
export interface CaseListItem {
  id: string;
  employee_id: string;
  employee_name: string;
  personnel_number: string;
  org_unit_name: string | null;
  location_name: string | null;
  measure_id: string;
  measure_code: string;
  measure_title: string;
  type: MeasureType;
  origin: "profil" | "individuell";
  status: "aktiv" | "nachgehend" | "beendet";
  due_date: string | null;
  light: Light | null;
  clarifications: string[];
  provider_name: string | null;
  last_offer_on: string | null;
  last_participation_on: string | null;
  open_response: boolean;
  certificate_missing: boolean;
}
export interface Offer {
  id: string;
  offered_on: string;
  channel: string;
  response: "offen" | "angenommen" | "abgelehnt";
  response_on: string | null;
  created_at: string;
  voided_at: string | null;
  void_reason: string | null;
  recorded_by_name: string | null;
}
export interface Completion {
  id: string;
  performed_on: string;
  source: "betriebsarzt_mobil" | "betriebsarzt_desktop" | "hr_nachweis";
  evidence_basis: string | null;
  evidence_reference: string | null;
  next_date: string | null;
  next_date_mode: "datum" | "keine_angabe";
  certificate_status: "ausstehend" | "vorhanden" | "geprueft";
  certificate_date: string | null;
  created_at: string;
  superseded_at: string | null;
  corrects_id: string | null;
  correction_reason: string | null;
  recorded_by_name: string | null;
  letter_reference: string | null;
  certificate: CertificateMeta | null;
}
export interface CaseDetail extends CaseListItem {
  reason: string | null;
  activity_start: string | null;
  activity_end: string | null;
  second_months: number | null;
  repeat_months: number | null;
  lead_months: number;
  conflict: string | null;
  conflict_confirmed_at: string | null;
  history: "neu" | "unbekannt" | "geklaert";
  target_date: string | null;
  provider_id: string | null;
  end_reason: string | null;
  phase: string;
  planning_from: string | null;
  physician_next_date: string | null;
  hints: string[];
  steps: { text: string; source: string }[];
  source_profiles: string[];
  offers: Offer[];
  completions: Completion[];
  measure_hazard: string;
  measure_legal_basis: string | null;
  subsequent: boolean;
  version: number;
  permissions: string[];
}
export interface CaseStatusItem {
  id: string;
  employee_name: string;
  org_unit_name: string | null;
  measure_title: string;
  due_date: string | null;
  light: Light | null;
  action_required: boolean;
  appointment_day: string | null;
}
export interface BulkResult {
  done: number;
  skipped: number;
  errors: string[];
}
export interface DashboardData {
  days: number;
  kpis: { key: string; label: string; count: number }[];
  lights: Record<string, number>;
  employee_clarifications: number;
  letters_drafts: number | null;
  letters_failed: number | null;
}
export interface PlanningData {
  start: string;
  months: string[];
  cells: {
    month: string;
    org_unit_id: string | null;
    org_unit_name: string;
    measure_code: string | null;
    measure_title: string | null;
    count: number;
    overdue: number;
  }[];
  undated: number;
  overdue_total: number;
}
export interface PhysicianCompletion {
  id: string;
  performed_on: string;
  next_date: string | null;
  next_date_mode: string;
  source: string;
  created_at: string;
  superseded_at: string | null;
  own: boolean;
  letter_reference: string | null;
  has_certificate: boolean;
}
export interface PhysicianCase {
  id: string;
  employee_name: string;
  personnel_number: string;
  measure_title: string;
  measure_code: string;
  type: MeasureType;
  status: string;
  due_date: string | null;
  completions: PhysicianCompletion[];
}

/** Mobile Quittierung (§7.2): Schreiben mit den Anlässen, für die der Betriebsarzt zuständig ist. */
export interface PhysicianLetterView {
  letter_id: string;
  reference: string;
  employee_name: string;
  personnel_number: string;
  appointment: { day: string; start_time: string | null; end_time: string | null; place: string } | null;
  qr_status: QrStatus | null;
  qr_valid_until: string | null;
  cases: PhysicianCase[];
}
export interface PhysicianConfirmResult {
  view: PhysicianLetterView;
  created: string[];
  already: string[];
}
export interface PhysicianAppointment {
  id: string;
  day: string;
  start_time: string | null;
  end_time: string | null;
  place: string;
  provider_name: string;
  people: {
    employee_name: string;
    personnel_number: string;
    letter_reference: string | null;
    cases: PhysicianCase[];
  }[];
}
export type QrStatus = "gueltig" | "abgelaufen" | "gesperrt";
export interface LetterQr {
  status: QrStatus;
  valid_until: string;
  issued_at: string;
  revoked_at: string | null;
  revoke_reason: string | null;
}
export interface CertificateMeta {
  id: string;
  mime: string;
  size: number;
  uploaded_via: "personalabteilung" | "betriebsarzt";
  uploaded_at: string;
}

// --------------------------------------------------------------------------- Termine und Schreiben

export interface AppointmentWarning {
  code: string;
  text: string;
  case_id: string | null;
}
export interface AppointmentListItem {
  id: string;
  provider_id: string;
  provider_name: string;
  day: string;
  start_time: string | null;
  end_time: string | null;
  place: string;
  location_name: string | null;
  capacity: number | null;
  status: "geplant" | "verschoben" | "abgesagt";
  assigned: number;
  warnings: AppointmentWarning[];
}
export interface Assignment {
  id: string;
  case_id: string;
  employee_id: string;
  employee_name: string;
  personnel_number: string;
  measure_title: string;
  type: MeasureType;
  due_date: string | null;
  status: string;
  status_changed_at: string;
}
export interface AppointmentChange {
  kind: string;
  before: Record<string, string | number | null>;
  after: Record<string, string | number | null> | null;
  reason: string | null;
  changed_at: string;
  changed_by_name: string | null;
}
export interface AppointmentDetail extends AppointmentListItem {
  note: string | null;
  version: number;
  assignments: Assignment[];
  hidden_assignments: number;
  changes: AppointmentChange[];
  letters: LetterListItem[];
}
export interface LetterListItem {
  id: string;
  reference: string;
  employee_id: string;
  employee_name: string;
  personnel_number: string;
  kind: string;
  channel: "email" | "papier";
  status: string;
  appointment_id: string | null;
  appointment_text: string | null;
  response_by: string | null;
  batch_id: string | null;
  measures: string[];
  created_at: string;
  released_at: string | null;
  sent_at: string | null;
  handed_over_on: string | null;
  failure_note: string | null;
}
export interface LetterDetail extends LetterListItem {
  version: number;
  cases: {
    case_id: string;
    measure_title: string;
    type: MeasureType;
    due_date: string | null;
    offer_id: string | null;
  }[];
  to_address: string | null;
  email_subject: string | null;
  email_body: string | null;
  letterhead_id: string | null;
  template_version_id: string | null;
  template_label: string | null;
  supersedes_id: string | null;
  appointment_before: string | null;
  send_attempt: number;
  mail_status: string | null;
  handover_note: string | null;
  cancel_reason: string | null;
  has_pdf: boolean;
  /** Inhalt nach Ablauf der Aufbewahrungsfrist gelöscht (Phase 5) */
  content_removed_at?: string | null;
  qr: LetterQr | null;
}
export interface LetterCheck {
  problems: string[];
  warnings: string[];
  subject: string;
  body: string;
  template_label: string | null;
  letterhead_name: string | null;
}
export interface Suggestion {
  case_id: string;
  employee_id: string;
  employee_name: string;
  personnel_number: string;
  org_unit_name: string | null;
  location_name: string | null;
  measure_title: string;
  type: MeasureType;
  due_date: string | null;
  light: Light;
  provider_id: string | null;
  provider_name: string | null;
  has_email: boolean;
  has_address: boolean;
  appointment_text: string | null;
}
export interface DraftsResult {
  letters: string[];
  batch_id: string | null;
  skipped: { case_id: string; reason: string }[];
  warnings: string[];
}
export interface BatchItem {
  letter_id: string;
  reference: string;
  employee_name: string;
  ok: boolean;
  status: string;
  message: string;
}
export interface TemplateListItem {
  id: string;
  kind: string;
  name: string;
  measure_id: string | null;
  measure_title: string | null;
  location_id: string | null;
  location_name: string | null;
  active: boolean;
  released_number: number | null;
  released_at: string | null;
  has_draft: boolean;
}
export interface TemplateVersion {
  id: string;
  number: number;
  status: "entwurf" | "freigegeben" | "ersetzt";
  pdf_body: string;
  email_subject: string;
  email_body: string;
  release_checklist: Record<string, boolean>;
  released_at: string | null;
  released_by_name: string | null;
  created_at: string;
  version: number;
}
export interface TemplateDetail extends TemplateListItem {
  versions: TemplateVersion[];
  used: number;
}
export interface NamedLabel {
  name: string;
  label: string;
}
export interface LetterSettings {
  sender_name: string;
  sender_contact: string;
  response_contact: string;
  response_days: number;
}
export interface Letterhead {
  id: string;
  name: string;
  valid_from: string | null;
  valid_until: string | null;
  org_unit_id: string | null;
  location_id: string | null;
  sha256: string;
  size: number;
  page_count: number;
  address_left: number;
  address_top: number;
  margin_left: number;
  margin_right: number;
  first_top: number;
  first_bottom: number;
  follow_top: number;
  follow_bottom: number;
  follow_page: "seite2" | "seite1" | "keine";
  qr_left: number;
  qr_top: number;
  qr_size: number;
  active: boolean;
  created_at: string;
  version: number;
}
export interface MailLogItem {
  id: string;
  created_at: string;
  status: string;
  audience: string;
  to_masked: string;
  subject: string;
  template_key: string;
  attempts: number;
  last_error: string | null;
  sent_at: string | null;
  related_type: string | null;
  can_retry: boolean;
}

// --------------------------------------------------------------------------- Jahresplanung (Phase 4)

export type PlanStatus = "entwurf" | "in_abstimmung" | "abgestimmt" | "freigegeben" | "geaendert";
export type PlanItemKind = "praxistag" | "zeitfenster" | "ersatztermin";
export type PlanParty = "betriebsarzt" | "arbeitsschutz";

export interface PlanListItem {
  id: string;
  year: number;
  title: string;
  status: PlanStatus;
  revision: number;
  released_revision: number | null;
  released_at: string | null;
  items: number;
}

export interface PlanItem {
  id: string;
  kind: PlanItemKind;
  status: "aktiv" | "entfallen";
  provider_id: string;
  provider_name: string;
  location_id: string | null;
  location_name: string | null;
  org_unit_id: string | null;
  org_unit_name: string | null;
  measure_id: string | null;
  measure_label: string | null;
  day_from: string;
  day_to: string;
  start_time: string | null;
  end_time: string | null;
  place: string | null;
  capacity: number | null;
  note: string | null;
  series_id: string | null;
  replaces_item_id: string | null;
  appointment_id: string | null;
  appointment_status: string | null;
  version: number;
}

export interface PlanReview {
  id: string;
  revision: number;
  party: PlanParty;
  result: "zugestimmt" | "rueckmeldung";
  channel: "konto" | "extern";
  participant: string | null;
  method: string | null;
  reviewed_on: string;
  comment: string | null;
  recorded_by: string | null;
  created_at: string;
  current: boolean;
}

export interface PlanProposal {
  id: string;
  revision: number;
  party: "betriebsarzt" | "arbeitsschutz" | "bereichsleitung";
  kind: "neu" | "aenderung" | "entfall";
  item_id: string | null;
  org_unit_id: string | null;
  org_unit_name: string | null;
  proposed: Record<string, string | number | null>;
  comment: string;
  status: "offen" | "uebernommen" | "abgelehnt";
  author: string | null;
  created_at: string;
  decided_by: string | null;
  decided_at: string | null;
  decision_note: string | null;
  own: boolean;
}

export interface PlanChange {
  id: string;
  revision: number;
  action: string;
  item_id: string | null;
  substantial: boolean;
  summary: string;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  reason: string | null;
  actor: string | null;
  created_at: string;
}

export interface PlanDetail {
  id: string;
  year: number;
  title: string;
  status: PlanStatus;
  revision: number;
  substantial_revision: number;
  review_started_at: string | null;
  released_revision: number | null;
  released_at: string | null;
  released_by: string | null;
  approvals: { party: PlanParty; review: PlanReview | null }[];
  release_blockers: string[];
  items: PlanItem[];
  reviews: PlanReview[];
  proposals: PlanProposal[];
  changes: PlanChange[];
  can: {
    manage: boolean;
    release: boolean;
    propose: boolean;
    review_physician: boolean;
    review_safety: boolean;
    analysis: boolean;
    appointments: boolean;
    export: boolean;
    export_current: boolean;
  };
  version: number;
}

export interface PlanChangeResult {
  items: string[];
  notices: string[];
}

export interface PlanMonth {
  month: string;
  due: number;
  covered: number;
  scheduled: number;
  uncovered: number;
  capacity: number;
  items: number;
  items_without_capacity: number;
  performed: number;
}

export interface PlanGap {
  month: string;
  reason: "nicht_geplant" | "kapazitaet" | "termin_nach_faelligkeit" | "ohne_dienst";
  count: number;
  earliest_due: string;
  provider_id: string | null;
  provider_name: string | null;
  location_id: string | null;
  location_name: string | null;
  measure_id: string;
  measure_label: string;
  suggested_from: string | null;
  suggested_to: string | null;
}

export interface PlanAnalysis {
  year: number;
  today: string;
  months: PlanMonth[];
  gaps: PlanGap[];
  overdue: number;
  load: Record<string, number>;
  overlaps: [string, string][];
}

// --- Phase 5: Berichte, Exporte, Aufbewahrung, Löschprüfung, Prüfeinsicht ---------------------------------

export interface ReportInfo {
  key: string;
  title: string;
  description: string;
  personal: boolean;
  filters: string[];
}
export interface ReportTable {
  title: string;
  columns: string[];
  rows: (string | number | null)[][];
  empty_text: string;
}
export interface ReportDocument {
  title: string;
  lines: string[];
  tables: ReportTable[];
}
export interface RetentionRule {
  category: string;
  label: string;
  start: string;
  months: number;
  min_months: number;
  basis: string;
  status: "entwurf" | "freigegeben";
  released_at: string | null;
  released_by_name: string | null;
  updated_at: string;
  updated_by_name: string | null;
  version: number;
}
export interface RetentionOverview {
  rules: RetentionRule[];
  info: { label: string; value: string; where: string }[];
  can_manage: boolean;
  can_release: boolean;
}
export interface RecordExtract {
  id: string;
  kind: "auszug" | "behoerde" | "verzicht";
  authority: string | null;
  reference: string | null;
  note: string | null;
  sha256: string | null;
  created_at: string;
  created_by_name: string | null;
}
export interface DeletionCandidate {
  employee_id: string;
  name: string;
  personnel_number: string;
  org_unit_name: string | null;
  employment_end: string | null;
  due_on: string | null;
  ready: boolean;
  open_checks: string[];
}
export interface DeletionReview {
  employee_id: string;
  name: string;
  personnel_number: string;
  org_unit_name: string | null;
  employment_end: string | null;
  due_on: string | null;
  ready: boolean;
  checks: { key: string; label: string; ok: boolean; detail: string }[];
  holds: {
    id: string;
    reason: string;
    review_on: string;
    created_at: string;
    created_by_name: string | null;
  }[];
  extracts: RecordExtract[];
  can_manage_holds: boolean;
}
export interface DeletionLogEntry {
  id: string;
  employee_id: string | null;
  deleted_at: string;
  kind: string;
  rule: string;
  executed_by_name: string | null;
  items: Record<string, number>;
}
export interface Inspection {
  id: string;
  created_at: string;
  user_name: string | null;
  employee_id: string | null;
  reason: string;
  reference: string | null;
}
export interface InspectionResult {
  inspection: Inspection;
  record: ReportDocument;
}
