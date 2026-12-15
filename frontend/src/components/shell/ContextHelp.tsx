import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import { helpFor, helpHref } from "../../pages/info/help";
import { Icon } from "./Icon";
import { hasSysRights } from "./nav";

/** Hilfe im Kontext (TA-H07): „?“ führt zum Handbuchabschnitt der aktuellen Seite. */
export default function ContextHelp() {
  const { pathname } = useLocation();
  const { can } = useAuth();
  const topic = helpFor(pathname);
  // Das Administrationshandbuch ist nur mit Sys-Rechten sichtbar (TA-H09).
  if (!topic || (topic.book === "admin" && !hasSysRights(can))) return null;
  const label = `Hilfe zu dieser Seite: ${topic.heading}`;
  return (
    <Link to={helpHref(topic)} className="icon-btn" aria-label={label} title={label}>
      <Icon name="help" size={22} />
    </Link>
  );
}
