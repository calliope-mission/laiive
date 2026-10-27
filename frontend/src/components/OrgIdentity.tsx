import { useEffect, useId, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import {
  useCreateClaim,
  useCreateOrg,
  useMyJoinRequests,
  useOrgMatch,
  useRequestJoin,
  useUpdateOrg,
  type MatchHit,
  type MemberRelation,
  type OrgKind,
  type OrgMatch,
} from "@/api/organizations";
import { usePromoterProfile } from "@/api/profile";
import { useAuth } from "@/auth/AuthProvider";
import { becomePromoter, PromoterRefreshError } from "@/auth/becomePromoter";
// Pro-palette primitives that happen to live under admin/ — see ProOrg.tsx.
import { Badge, Panel } from "@/admin/ui";
import { Label } from "@/components/ui/Label";
import { Button } from "@/components/ui/Button";
import { Input, PRO_FIELD } from "@/components/ui/Input";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";

/** The first question's answers, in the order asked. "other" founds an agency. */
const KINDS: OrgKind[] = ["artist", "promoter", "venue", "agency"];
const RELATIONS: MemberRelation[] = ["owner", "employee", "freelance", "member"];

/** An organisation's kind, as its badge names it. */
export function kindLabel(kind: OrgKind, t: ReturnType<typeof useTranslation>["t"]) {
  const label: Record<OrgKind, string> = {
    venue: t.org.kindVenue,
    artist: t.org.kindArtist,
    promoter: t.org.kindPromoter,
    agency: t.org.kindAgency,
  };
  return label[kind];
}

/** A seat's relation to the organisation, as the roster and its select name it. */
export function relationLabel(relation: MemberRelation, t: ReturnType<typeof useTranslation>["t"]) {
  const label: Record<MemberRelation, string> = {
    owner: t.org.relationOwner,
    employee: t.org.relationEmployee,
    freelance: t.org.relationFreelance,
    member: t.org.relationMember,
  };
  return label[relation];
}

/** Native select in the pro skin; the roster on /pro/org edits a seat's relation with it. */
export function RelationSelect({
  value,
  onChange,
  disabled,
}: {
  value: MemberRelation | "";
  onChange: (next: MemberRelation) => void;
  disabled?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <select
      required
      value={value}
      disabled={disabled}
      onChange={(event) => onChange(event.target.value as MemberRelation)}
      aria-label={t.org.relation}
      className={cn(
        "h-11 w-full rounded-full border px-4 text-base [color-scheme:dark]",
        "focus-visible:outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-50",
        PRO_FIELD,
        !value && "text-pro-dim",
      )}
    >
      <option value="" disabled>
        {t.org.relationPlaceholder}
      </option>
      {RELATIONS.map((option) => (
        <option key={option} value={option}>
          {relationLabel(option, t)}
        </option>
      ))}
    </select>
  );
}

type Step = "ask" | "match" | "waiting" | "form";

/**
 * The start, in three questions: what you are, what it is called, where you
 * are. Then the name is checked against what is already on laiive — an
 * organisation by that name, a venue or artist in the graph — so a newcomer
 * asks to join an existing one instead of founding its twin. Only then the
 * form, prefilled with the answers, which founds the organisation.
 *
 * Mounted on /pro the first time a signed-in account opens it and on
 * /pro/org's empty state — the same component, so the answers are typed
 * exactly once. It is also the door for an account that is not a promoter
 * yet: writing the promoter_profiles row is the grant (becomePromoter), and
 * the RPC reads user_roles directly, so founding the org right after works
 * before the refreshed JWT lands. Founding ends on /pro/org, where what the
 * organisation manages is listed and editable.
 */
export function OrgIdentity() {
  const { user, role } = useAuth();
  const { t, language } = useTranslation();
  const navigate = useNavigate();
  const id = useId();
  const create = useCreateOrg(user?.id);
  const update = useUpdateOrg(user?.id);
  const claim = useCreateClaim(undefined);
  const match = useOrgMatch();
  const requestJoin = useRequestJoin(user?.id);
  const { data: waitingOn } = useMyJoinRequests(user?.id);
  const { data: promoter } = usePromoterProfile(user?.id);

  const [step, setStep] = useState<Step>("ask");
  const [kind, setKind] = useState<OrgKind | null>(null);
  // Seeded from the free-text profile so the first org is one keystroke, not
  // a retype. `null` means untouched — a plain string fell back to the seed
  // on deleting the last character, so the name could not be cleared.
  const [name, setName] = useState<string | null>(null);
  const shown = name ?? promoter?.org_name ?? "";
  const [city, setCity] = useState("");
  const [found, setFound] = useState<OrgMatch | null>(null);
  /** The graph venue or artist the person said is theirs: claimed after founding. */
  const [claimHit, setClaimHit] = useState<MatchHit | null>(null);
  // The form's fields, seeded from the answers and the account: the contact
  // email from the sign-in, the address from the city. Same null-means-untouched.
  const [email, setEmail] = useState<string | null>(null);
  const contactEmail = email ?? user?.email ?? "";
  const [website, setWebsite] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState<string | null>(null);
  const shownAddress = address ?? city;

  // A request already out — another tab, an earlier visit — opens on the
  // waiting note rather than on the questions it was the answer to.
  useEffect(() => {
    if (waitingOn?.length) setStep("waiting");
  }, [waitingOn?.length]);

  const askLabel: Record<OrgKind, string> = {
    artist: t.org.askArtist,
    promoter: t.org.askPromoter,
    venue: t.org.askVenue,
    agency: t.org.askOther,
  };
  const nameLabel: Record<OrgKind, string> = {
    artist: t.org.nameArtist,
    promoter: t.org.namePromoter,
    venue: t.org.nameVenue,
    agency: t.org.nameAgency,
  };

  const toForm = () => setStep("form");

  const next = async () => {
    const typed = shown.trim();
    if (!kind || !typed || !city.trim()) return;
    let result: OrgMatch;
    try {
      result = await match.mutateAsync({ kind, name: typed, city: city.trim() });
    } catch {
      // The check is a courtesy against duplicates, not a gate: a failed one
      // must not stand between somebody and their organisation.
      toForm();
      return;
    }
    setFound(result);
    if (result.orgs.length || result.hits.length) setStep("match");
    else toForm();
  };

  const askJoin = async (orgId: string) => {
    try {
      await requestJoin.mutateAsync(orgId);
      toast.success(t.org.joinSent);
      setStep("waiting");
    } catch (error) {
      // 409: a request is already waiting there, which is the state to show.
      if (error instanceof ApiError && error.status === 409) setStep("waiting");
      else toast.error(t.org.joinFailed);
    }
  };

  const submit = async () => {
    const displayName = shown.trim();
    if (!user || !kind || !displayName) return;
    const wasPro = role === "pro" || role === "admin";
    let orgId: string;
    try {
      // Order matters: create_organization refuses a caller whose user_roles
      // row still says 'user', and the grant is what flips that row.
      if (!wasPro) await becomePromoter(user.id, displayName, language);
      orgId = await create.mutateAsync({
        kind,
        display_name: displayName,
        website: website.trim() || null,
        phone: phone.trim() || null,
        contact_email: contactEmail.trim() || null,
      });
    } catch (error) {
      toast.error(
        error instanceof PromoterRefreshError
          ? t.auth.promoterSessionStale
          : error instanceof Error
            ? error.message
            : t.org.saveFailed,
      );
      return;
    }
    // Not fatal from here: the organisation exists and the owner seat is
    // taken. The address is not a parameter of create_organization, so it is
    // one patch after, under the seat just taken; the claim is the picked hit.
    const street = shownAddress.trim();
    if (street) {
      try {
        await update.mutateAsync({ orgId, patch: { address: street } });
      } catch {
        toast.error(t.org.saveFailed);
      }
    }
    if (claimHit && (kind === "venue" || kind === "artist")) {
      try {
        await claim.mutateAsync({ org_id: orgId, entity_type: kind, entity_uid: claimHit.uid });
      } catch {
        toast.error(t.org.claimFailed);
      }
    }
    toast.success(wasPro ? t.org.saved : t.account.becamePromoter);
    navigate("/pro/org");
  };

  const field = (
    key: string,
    label: string,
    value: string,
    set: (next: string) => void,
    extra: { type?: string; autoComplete?: string; placeholder?: string } = {},
  ) => (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`${id}-${key}`}>{label}</Label>
      <Input
        id={`${id}-${key}`}
        tone="pro"
        value={value}
        onChange={(event) => set(event.target.value)}
        type={extra.type}
        autoComplete={extra.autoComplete}
        placeholder={extra.placeholder}
      />
    </div>
  );

  const title =
    step === "waiting" ? t.org.joinSent : step === "match" ? t.org.matchTitle : t.org.noneTitle;

  return (
    <Panel className="flex w-full max-w-xl flex-col gap-3.5 px-5 py-[18px] text-left">
      <span className="font-bebas text-xl tracking-[0.03em] text-pro-fg">{title}</span>

      {step === "ask" && (
        <>
          <p className="text-sm leading-[1.5] text-pro-muted">{t.org.noneNote}</p>
          <div className="flex flex-wrap gap-2" role="group" aria-label={t.org.noneTitle}>
            {KINDS.map((option) => (
              <Button
                key={option}
                variant={option === kind ? "cyan" : "proNeutral"}
                aria-pressed={option === kind}
                onClick={() => setKind(option)}
              >
                {askLabel[option]}
              </Button>
            ))}
          </div>
          {field("name", kind ? nameLabel[kind] : t.org.nameAny, shown, setName, {
            autoComplete: "organization",
            placeholder: t.org.namePlaceholder,
          })}
          {field("city", t.org.cityQuestion, city, setCity, {
            autoComplete: "address-level2",
            placeholder: t.org.cityPlaceholder,
          })}
          <Button
            variant="cream"
            className="self-start"
            onClick={() => void next()}
            disabled={match.isPending || !kind || !shown.trim() || !city.trim()}
          >
            {t.org.next}
          </Button>
        </>
      )}

      {step === "match" && found && (
        <>
          <ul className="flex flex-col gap-2">
            {found.orgs.map((org) => (
              <li
                key={org.id}
                className="flex flex-wrap items-center gap-2 rounded-[14px] bg-pro-elevated px-3 py-2.5"
              >
                <span className="min-w-0 flex-1 text-md text-pro-fg">
                  {t.org.orgExists(org.display_name)}
                </span>
                <Button
                  variant="cyan"
                  onClick={() => void askJoin(org.id)}
                  disabled={requestJoin.isPending}
                >
                  {t.org.askJoin}
                </Button>
              </li>
            ))}
          </ul>
          {found.hits.length > 0 && <Label>{t.org.isThisYou}</Label>}
          <ul className="flex flex-col gap-2">
            {found.hits.map((hit) => {
              const holder = hit.managed_by;
              return (
                <li
                  key={hit.uid}
                  className="flex flex-wrap items-center gap-2 rounded-[14px] bg-pro-elevated px-3 py-2.5"
                >
                  <span className="min-w-0 flex-1 truncate text-md text-pro-fg">{hit.name}</span>
                  {hit.city && <span className="text-sm text-pro-dim">{hit.city}</span>}
                  {holder ? (
                    <>
                      <span className="text-sm text-pro-dim">{t.org.runBy(holder.display_name)}</span>
                      <Button
                        variant="cyan"
                        onClick={() => void askJoin(holder.org_id)}
                        disabled={requestJoin.isPending}
                      >
                        {t.org.askJoinThem}
                      </Button>
                    </>
                  ) : (
                    <Button
                      variant="cyan"
                      onClick={() => {
                        setClaimHit(hit);
                        toForm();
                      }}
                    >
                      {t.org.thatsMe}
                    </Button>
                  )}
                </li>
              );
            })}
          </ul>
          <Button variant="proNeutral" className="self-start" onClick={toForm}>
            {t.org.noneOfThese}
          </Button>
        </>
      )}

      {step === "waiting" && (
        <>
          <p className="text-sm leading-[1.5] text-pro-muted">{t.org.joinWaiting}</p>
          <Button variant="proNeutral" className="self-start" onClick={() => setStep("ask")}>
            {t.org.joinOwnInstead}
          </Button>
        </>
      )}

      {step === "form" && kind && (
        <>
          <div className="flex flex-col gap-1.5">
            <div className="flex items-center gap-2">
              <Label htmlFor={`${id}-display`}>{t.org.name}</Label>
              <Badge>{kindLabel(kind, t)}</Badge>
            </div>
            <Input
              id={`${id}-display`}
              tone="pro"
              value={shown}
              onChange={(event) => setName(event.target.value)}
              placeholder={t.org.namePlaceholder}
              autoComplete="organization"
            />
          </div>
          <div className="grid gap-x-5 gap-y-3.5 sm:grid-cols-2">
            {field("email", t.org.contactEmail, contactEmail, setEmail, {
              type: "email",
              autoComplete: "email",
            })}
            {field("website", t.org.website, website, setWebsite, {
              type: "url",
              autoComplete: "url",
              placeholder: "https://",
            })}
            {field("phone", t.org.phone, phone, setPhone, { type: "tel", autoComplete: "tel" })}
            {field("address", t.org.address, shownAddress, setAddress, {
              autoComplete: "street-address",
            })}
          </div>
          <p className="text-sm leading-[1.45] text-pro-dim">{t.org.evidenceHint}</p>
          <Button
            variant="cream"
            className="self-start"
            onClick={() => void submit()}
            disabled={create.isPending || !shown.trim()}
          >
            {t.org.create}
          </Button>
        </>
      )}
    </Panel>
  );
}
