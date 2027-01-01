import { Link } from "react-router-dom";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { LINK } from "@/lib/link";

/** The small way to /privacy, at the foot of the screens a newcomer meets. */
export function PrivacyLink() {
  const { t } = useTranslation();
  return (
    <Link to="/privacy" className={cn("inline-flex min-h-11 items-center self-center text-sm", LINK)}>
      {t.menu.privacy}
    </Link>
  );
}
