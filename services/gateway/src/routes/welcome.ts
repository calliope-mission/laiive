import type { FastifyInstance } from "fastify";
import type { GatewayConfig } from "../config.js";
import { createSupabaseAdmin } from "../supabaseAdmin.js";

const SITE = "https://laiive.com";
const FROM = "laiive <hola@laiive.com>";

/** What a Supabase Database Webhook posts for a row change. */
interface HookPayload {
  type?: unknown;
  table?: unknown;
  record?: { user_id?: unknown; role?: unknown } | null;
  old_record?: { role?: unknown } | null;
}

interface ProfileRow {
  display_name: string | null;
  ui_language: string;
}

type Mail = { subject: string; text: (name: string, kit: string) => string };

/**
 * The welcome, in the five UI languages (plans/pro-welcome-and-print-kit.md).
 * Plain text, lowercase, as the app writes: the goal, the small venues and
 * their communities, the four things a pro account buys, the print kit, the
 * first night. `name` is the profile's display name, empty when unset.
 */
const MAIL: Record<string, Mail> = {
  en: {
    subject: "welcome to laiive pro",
    text: (name, kit) => `hi${name && ` ${name}`},

laiive answers one question: what's on tonight, live, near me. we put small venues, bands and their communities first, and pull people out of the infinite scroll and into a room with music in it.

as a pro account, your nights:
- appear first in every answer that fits them
- show a tick: confirmed by you, not scraped
- stay correct: you edit the night, the place, the names
- are yours: you own the information

put laiive on your door. your print kit (A3, A4, A5, A6 posters and stickers, with a QR code to laiive.com) is ready for the print shop:
${kit}
it is always in your account menu, under "print kit".

publish your first night: ${SITE}/pro

laiive
`,
  },
  es: {
    subject: "te damos la bienvenida a laiive pro",
    text: (name, kit) => `hola${name && ` ${name}`},

laiive responde a una pregunta: qué hay esta noche, en directo, cerca de mí. ponemos por delante a las salas pequeñas, a las bandas y a sus comunidades, y sacamos a la gente del scroll infinito para llevarla a una sala con música dentro.

con tu cuenta pro, tus noches:
- aparecen primero en cada respuesta que encaja con ellas
- llevan un tick: confirmadas por ti, no rastreadas
- se mantienen correctas: tú editas la noche, el sitio, los nombres
- son tuyas: la información te pertenece

pon laiive en tu puerta. tu kit de impresión (carteles A3, A4, A5, A6 y pegatinas, con un código QR a laiive.com) está listo para la imprenta:
${kit}
lo tienes siempre en el menú de tu cuenta, en "kit de impresión".

publica tu primera noche: ${SITE}/pro

laiive
`,
  },
  it: {
    subject: "ti diamo il benvenuto su laiive pro",
    text: (name, kit) => `ciao${name && ` ${name}`},

laiive risponde a una domanda: cosa c'è stasera, dal vivo, vicino a me. mettiamo davanti i locali piccoli, le band e le loro comunità, e tiriamo fuori le persone dallo scroll infinito per portarle in una sala con la musica dentro.

con il tuo account pro, le tue serate:
- compaiono per prime in ogni risposta che le riguarda
- portano una spunta: confermate da te, non raccolte da un robot
- restano corrette: la serata, il posto, i nomi li modifichi tu
- sono tue: l'informazione ti appartiene

metti laiive sulla tua porta. il tuo kit di stampa (poster A3, A4, A5, A6 e adesivi, con un codice QR a laiive.com) è pronto per la tipografia:
${kit}
lo trovi sempre nel menu del tuo account, sotto "kit di stampa".

pubblica la tua prima serata: ${SITE}/pro

laiive
`,
  },
  ca: {
    subject: "et donem la benvinguda a laiive pro",
    text: (name, kit) => `hola${name && ` ${name}`},

laiive respon a una pregunta: què hi ha aquesta nit, en directe, a prop meu. posem al davant les sales petites, les bandes i les seves comunitats, i traiem la gent de l'scroll infinit per portar-la a una sala amb música a dins.

amb el teu compte pro, les teves nits:
- apareixen primer a cada resposta que hi encaixa
- porten un tic: confirmades per tu, no rastrejades
- es mantenen correctes: tu edites la nit, el lloc, els noms
- són teves: la informació et pertany

posa laiive a la teva porta. el teu kit d'impressió (cartells A3, A4, A5, A6 i adhesius, amb un codi QR a laiive.com) és a punt per a la impremta:
${kit}
el tens sempre al menú del teu compte, a "kit d'impressió".

publica la teva primera nit: ${SITE}/pro

laiive
`,
  },
  fr: {
    subject: "bienvenue sur laiive pro",
    text: (name, kit) => `salut${name && ` ${name}`},

laiive répond à une question : qu'est-ce qu'il y a ce soir, en live, près de moi. on met en avant les petites salles, les groupes et leurs communautés, et on sort les gens du scroll infini pour les amener dans une salle avec de la musique dedans.

avec ton compte pro, tes soirées :
- apparaissent en premier dans chaque réponse qui leur correspond
- portent une coche : confirmées par toi, pas aspirées
- restent justes : la soirée, le lieu, les noms, c'est toi qui les modifies
- sont à toi : l'information t'appartient

mets laiive sur ta porte. ton kit d'impression (affiches A3, A4, A5, A6 et stickers, avec un QR code vers laiive.com) est prêt pour l'imprimeur :
${kit}
il est toujours dans le menu de ton compte, sous « kit d'impression ».

publie ta première soirée : ${SITE}/pro

laiive
`,
  },
};

/**
 * The pro welcome mail. An account becomes pro in one place, the
 * `user_roles` row flipping to 'pro' (two triggers feed it: the three
 * questions and a seat landing), so a Supabase Database Webhook on that row
 * is the one hook that sees every way in. It posts here with the secret in
 * `x-hook-secret`; the route reads the email off the auth admin API and the
 * name and language off the profile, and sends one plain-text mail through
 * Resend. One try, no table: the transition happens once per account, and a
 * missed welcome is cheaper than a retry storm over a mail.
 */
export function registerWelcome(app: FastifyInstance, config: GatewayConfig): void {
  const db = createSupabaseAdmin(config);
  const authHeaders = {
    apikey: config.supabaseServiceRoleKey,
    authorization: `Bearer ${config.supabaseServiceRoleKey}`,
  };

  async function send(userId: string): Promise<void> {
    if (!config.resendApiKey) throw new Error("RESEND_API_KEY unset");
    const lookup = await fetch(`${config.supabaseUrl}/auth/v1/admin/users/${encodeURIComponent(userId)}`, {
      headers: authHeaders,
    });
    if (!lookup.ok) throw new Error(`auth admin ${lookup.status}`);
    const { email } = (await lookup.json()) as { email?: unknown };
    if (typeof email !== "string" || !email) throw new Error("user has no email");
    const [profile] = await db.select<ProfileRow>(
      "profiles",
      `select=display_name,ui_language&id=eq.${encodeURIComponent(userId)}`,
    );
    const lang = profile && profile.ui_language in MAIL ? profile.ui_language : "en";
    const mail = MAIL[lang]!;
    const response = await fetch(`${config.resendUrl}/emails`, {
      method: "POST",
      headers: { "content-type": "application/json", authorization: `Bearer ${config.resendApiKey}` },
      body: JSON.stringify({
        from: FROM,
        to: [email],
        subject: mail.subject,
        text: mail.text(profile?.display_name?.trim() ?? "", `${SITE}/print/laiive-print-${lang}.zip`),
      }),
    });
    if (!response.ok) throw new Error(`resend ${response.status}: ${(await response.text()).slice(0, 200)}`);
  }

  app.post("/api/hooks/pro-welcome", async (request, reply) => {
    // The secret is the whole authentication: Supabase holds it in the
    // webhook's headers, Fly in the gateway's secrets, the repo in neither.
    // Unset, the route refuses everything rather than trusting everyone.
    if (!config.welcomeHookSecret || request.headers["x-hook-secret"] !== config.welcomeHookSecret) {
      return reply.code(401).send({ error: "hook secret required" });
    }
    const body = request.body as HookPayload | null;
    const userId = body?.record?.user_id;
    const becamePro = body?.record?.role === "pro" && body?.old_record?.role !== "pro";
    if (typeof userId === "string" && becamePro) {
      try {
        await send(userId);
      } catch (error) {
        request.log.warn({ err: error, userId }, "welcome mail not sent");
      }
    }
    // 204 whatever happened: the webhook has nothing useful to do with a failure.
    return reply.code(204).send();
  });
}
