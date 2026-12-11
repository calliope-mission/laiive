import type { OrgRole } from "@/api/organizations";
import type { Translations } from "@/i18n/translations";

/** A seat's name in the reader's language. The account page and the organisation page both print it. */
export function seatLabel(role: OrgRole, t: Translations): string {
  return role === "owner" ? t.org.seatOwner : role === "admin" ? t.org.seatAdmin : t.org.seatMember;
}
