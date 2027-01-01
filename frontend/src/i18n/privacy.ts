import type { Language } from "./translations";

/**
 * The privacy page's text. Its own file, loaded with the page, so the chat's
 * first load does not carry it. The five languages say the same, block by
 * block: Privacy.test.tsx compares their shape and their numbers.
 *
 * Every sentence is a promise the code has to keep. What keeps each one, and
 * what to change with it, is in docs/plans/privacy-page.md.
 */

/** A paragraph, or a list of points. */
export type Block = string | readonly string[];

export interface PrivacyText {
  title: string;
  changed: (day: string) => string;
  intro: string;
  sections: readonly { title: string; body: readonly Block[] }[];
}

/** The day this text last changed, in every language at once. */
export const CHANGED = "2027-01-01";

export const privacy: Record<Language, PrivacyText> = {
  en: {
    title: "Privacy",
    changed: (day) => `Last changed: ${day}`,
    intro:
      "laiive tells you what live music is on tonight. This page says what we keep about you, why, for how long, and how to have it deleted.",
    sections: [
      {
        title: "In short",
        body: [
          [
            "You can use the chat without an account, and without sharing where you are.",
            "We keep chats for 90 days, to see where laiive got it wrong. The few we study, we keep for up to one year.",
            "No ads, no trackers, no cookies. We never sell your data.",
            "Write to hola@laiive.com and we delete what we have about you.",
          ],
        ],
      },
      {
        title: "Who is responsible",
        body: [
          "laiive.com, in Italy, is responsible for your data. For anything on this page, write to hola@laiive.com.",
        ],
      },
      {
        title: "When you use the chat, we keep",
        body: [
          [
            "What you write and what laiive answers, with the time, your language and your time zone. If you are signed in, we note your account too.",
            "A random number for each chat, so that we can read its messages together.",
            "Where you are, only if your browser asks and you say yes. We round it to about 100 metres, use it to find what is near you, and keep it with your message.",
            "Your thumbs up or down, and your reason if you write one.",
          ],
          "If you talk instead of typing, we turn the recording into text and do not keep the recording.",
          "We read some chats to see where laiive went wrong. A question it got wrong can become a test, rewritten so that nobody can be recognised. Please leave out anything you would not want us to read.",
        ],
      },
      {
        title: "When you have an account, we keep",
        body: [
          [
            "Your email address, your name if you give one, and your password in a form that nobody can read. If you sign in with Google, Google gives us your name, your email address and a link to your picture.",
            "Your language, and your home town, your usual places and the music you like, if you fill them in. The nights you save.",
            "The time, IP address and browser of each sign-in, for security.",
          ],
        ],
      },
      {
        title: "When you publish nights, we also keep",
        body: [
          [
            "Your organisation's name, kind, address, website, phone and email. People in the same organisation see each other's names. If you invite somebody, we keep the email address you type.",
            "What you write to us to publish a night, and who changed what on a listing. We read flyers, documents and recordings, and do not keep the files.",
          ],
          "The nights you publish, and the photos you add, are public.",
        ],
      },
      {
        title: "If you play, run a venue or organise nights",
        body: [
          "We collect the names of artists, venues and organisers from public pages and posts, such as venue calendars and ticket sites, and from the people who publish their nights here. If something about you is wrong, or you do not want to be listed, write to us.",
        ],
      },
      {
        title: "Why we are allowed to",
        body: [
          [
            "To answer you and to run your account: you asked us to, and we cannot do it without this data (in the law's words, a contract).",
            "To use your position: you said yes in your browser. You can take that back there at any time.",
            "To fix wrong answers, stop misuse and list public nights: our legitimate interest, as the law calls it. You can object.",
          ],
        ],
      },
      {
        title: "Who else handles it",
        body: [
          "These companies work for us:",
          [
            "Supabase keeps accounts, chats and saved nights, in Frankfurt, Germany.",
            "Neo4j keeps the list of nights, venues and artists. It gets the place you ask about and, when you share it, your rounded position, to find what is near you. It does not learn who asked.",
            "Fly.io runs our servers, in Frankfurt.",
            "Cloudflare delivers the website.",
            "OpenAI and Anthropic are the AI. Anthropic works out what you are asking for. OpenAI writes the answers, turns speech into text and reads flyers. They get what you write, the last messages of the same chat, and the places and music in your account. They do not get your name, your email address or your position, only that you shared one. The nights near you can still tell them which area you are in. They do not train their models on any of it. OpenAI can keep it for up to 30 days, to check for misuse.",
            "OpenStreetMap looks up the places you name. It does not learn who asked.",
            "OpenFreeMap draws the map. When you open the map, it sees your IP address and the area you look at.",
            "Google, only if you sign in with Google.",
            "Piensa Solutions holds our mailbox, if you write to us.",
          ],
          "Some of them are in the United States. They work under the European Union's standard contract terms or the EU–US Data Privacy Framework. We give your data to nobody else, unless the law makes us.",
        ],
      },
      {
        title: "How long we keep it",
        body: [
          [
            "Chats and answers: 90 days. Those with a thumbs down, and those we pick to check an answer: one year.",
            "What you write to publish a night: 90 days. If it could not be published, or was already listed: one year.",
            "Your IP address: one minute, to limit how fast one person can ask. After that only as a code, for two days.",
            "Your account, with its sign-ins: until you ask us to delete it.",
            "The email address of somebody you invited who never joined: until 90 days after the invitation ends.",
            "The nights you publish: as long as they are listed.",
          ],
        ],
      },
      {
        title: "In your browser",
        body: [
          "laiive sets no cookies. Your browser itself remembers your language, light or dark, list or map, the last position you shared, that you are signed in, and that you have seen the promoter's video. If you sign up as a promoter, it also remembers your email address until you come back from the confirmation email. The chat disappears when you close the tab. You can clear all of it in your browser's settings.",
        ],
      },
      {
        title: "Your rights",
        body: [
          "You can ask us for a copy of what we have about you, and ask us to correct it, delete it, or stop using it. Write to hola@laiive.com, from your account's email address if you have one. We answer within one month.",
          "A chat without an account carries no name. Tell us the day, the time and what you wrote, and we look for it.",
          "If our answer is not good enough, you can complain to the data protection authority of your country. Ours is Italy's, the Garante per la protezione dei dati personali (garanteprivacy.it).",
          "laiive takes no decisions about you on its own. What you save in your account only shapes your own answers.",
        ],
      },
      {
        title: "Changes",
        body: [
          "If we change something that matters to you, we say so at the top of this page before it starts.",
        ],
      },
    ],
  },

  es: {
    title: "Privacidad",
    changed: (day) => `Último cambio: ${day}`,
    intro:
      "laiive te dice qué música en directo hay esta noche. Esta página explica qué guardamos sobre ti, por qué, durante cuánto tiempo y cómo pedir que lo borremos.",
    sections: [
      {
        title: "En pocas palabras",
        body: [
          [
            "Puedes usar el chat sin cuenta y sin compartir dónde estás.",
            "Guardamos los chats 90 días, para ver en qué se equivocó laiive. Los pocos que estudiamos los guardamos hasta un año.",
            "Sin anuncios, sin rastreadores, sin cookies. Nunca vendemos tus datos.",
            "Escribe a hola@laiive.com y borramos lo que tenemos sobre ti.",
          ],
        ],
      },
      {
        title: "Quién es el responsable",
        body: [
          "laiive.com, en Italia, es responsable de tus datos. Para cualquier cosa de esta página, escribe a hola@laiive.com.",
        ],
      },
      {
        title: "Cuando usas el chat, guardamos",
        body: [
          [
            "Lo que escribes y lo que laiive responde, con la hora, tu idioma y tu zona horaria. Si has iniciado sesión, anotamos también tu cuenta.",
            "Un número al azar para cada chat, para poder leer juntos sus mensajes.",
            "Dónde estás, solo si tu navegador te lo pregunta y dices que sí. Lo redondeamos a unos 100 metros, lo usamos para encontrar lo que tienes cerca y lo guardamos con tu mensaje.",
            "Tu pulgar arriba o abajo, y el motivo si lo escribes.",
          ],
          "Si hablas en vez de escribir, pasamos la grabación a texto y no guardamos la grabación.",
          "Leemos algunos chats para ver en qué falló laiive. Una pregunta mal respondida puede convertirse en una prueba, reescrita para que nadie pueda ser reconocido. Por favor, no escribas nada que no quieras que leamos.",
        ],
      },
      {
        title: "Cuando tienes una cuenta, guardamos",
        body: [
          [
            "Tu correo electrónico, tu nombre si lo das y tu contraseña en una forma que nadie puede leer. Si entras con Google, Google nos da tu nombre, tu correo y un enlace a tu foto.",
            "Tu idioma, y tu ciudad, tus lugares habituales y la música que te gusta, si los rellenas. Las noches que guardas.",
            "La hora, la dirección IP y el navegador de cada inicio de sesión, por seguridad.",
          ],
        ],
      },
      {
        title: "Cuando publicas noches, guardamos también",
        body: [
          [
            "El nombre, el tipo, la dirección, la web, el teléfono y el correo de tu organización. Las personas de una misma organización ven los nombres de las demás. Si invitas a alguien, guardamos el correo que escribes.",
            "Lo que nos escribes para publicar una noche, y quién cambió qué en una ficha. Leemos carteles, documentos y grabaciones, y no guardamos los archivos.",
          ],
          "Las noches que publicas y las fotos que añades son públicas.",
        ],
      },
      {
        title: "Si tocas, llevas una sala u organizas noches",
        body: [
          "Recogemos los nombres de artistas, salas y organizadores de páginas y publicaciones públicas, como las agendas de las salas y las webs de entradas, y de quienes publican aquí sus noches. Si algo sobre ti está mal, o no quieres aparecer, escríbenos.",
        ],
      },
      {
        title: "Por qué podemos hacerlo",
        body: [
          [
            "Para responderte y llevar tu cuenta: nos lo has pedido, y no podemos hacerlo sin estos datos (en palabras de la ley, un contrato).",
            "Para usar tu posición: dijiste que sí en tu navegador. Puedes retirarlo ahí cuando quieras.",
            "Para corregir respuestas equivocadas, frenar los abusos y mostrar noches públicas: nuestro interés legítimo, como lo llama la ley. Puedes oponerte.",
          ],
        ],
      },
      {
        title: "Quién más los trata",
        body: [
          "Estas empresas trabajan para nosotros:",
          [
            "Supabase guarda las cuentas, los chats y las noches guardadas, en Fráncfort, Alemania.",
            "Neo4j guarda la lista de noches, salas y artistas. Recibe el lugar por el que preguntas y, cuando la compartes, tu posición redondeada, para encontrar lo que tienes cerca. No sabe quién pregunta.",
            "Fly.io hace funcionar nuestros servidores, en Fráncfort.",
            "Cloudflare entrega la web.",
            "OpenAI y Anthropic son la IA. Anthropic entiende qué estás pidiendo. OpenAI escribe las respuestas, pasa la voz a texto y lee los carteles. Reciben lo que escribes, los últimos mensajes del mismo chat, y los lugares y la música de tu cuenta. No reciben tu nombre, tu correo ni tu posición, solo que has compartido una. Las noches que tienes cerca pueden indicarles igualmente en qué zona estás. No entrenan sus modelos con nada de esto. OpenAI puede guardarlo hasta 30 días, para comprobar si hay abusos.",
            "OpenStreetMap busca los lugares que nombras. No sabe quién pregunta.",
            "OpenFreeMap dibuja el mapa. Cuando abres el mapa, ve tu dirección IP y la zona que miras.",
            "Google, solo si entras con Google.",
            "Piensa Solutions aloja nuestro buzón, si nos escribes.",
          ],
          "Algunas están en Estados Unidos. Trabajan con las cláusulas contractuales tipo de la Unión Europea o con el Marco de Privacidad de Datos UE-EE. UU. No damos tus datos a nadie más, salvo que la ley nos obligue.",
        ],
      },
      {
        title: "Cuánto tiempo los guardamos",
        body: [
          [
            "Chats y respuestas: 90 días. Los que tienen un pulgar abajo, y los que elegimos para revisar una respuesta: un año.",
            "Lo que escribes para publicar una noche: 90 días. Si no se pudo publicar, o ya estaba en la lista: un año.",
            "Tu dirección IP: un minuto, para limitar lo rápido que puede preguntar una persona. Después, solo como un código, durante dos días.",
            "Tu cuenta, con sus inicios de sesión: hasta que nos pidas borrarla.",
            "El correo de alguien a quien invitaste y que nunca se unió: hasta 90 días después de que termine la invitación.",
            "Las noches que publicas: mientras estén en la lista.",
          ],
        ],
      },
      {
        title: "En tu navegador",
        body: [
          "laiive no pone cookies. Es tu navegador el que recuerda tu idioma, claro u oscuro, lista o mapa, la última posición que compartiste, que has iniciado sesión y que ya has visto el vídeo para promotores. Si te registras como promotor, recuerda también tu correo hasta que vuelves desde el correo de confirmación. El chat desaparece cuando cierras la pestaña. Puedes borrarlo todo en los ajustes de tu navegador.",
        ],
      },
      {
        title: "Tus derechos",
        body: [
          "Puedes pedirnos una copia de lo que tenemos sobre ti, y pedirnos que lo corrijamos, lo borremos o dejemos de usarlo. Escribe a hola@laiive.com, desde el correo de tu cuenta si tienes una. Respondemos en un mes como máximo.",
          "Un chat sin cuenta no lleva nombre. Dinos el día, la hora y lo que escribiste, y lo buscamos.",
          "Si nuestra respuesta no te convence, puedes reclamar ante la autoridad de protección de datos de tu país. La nuestra es la italiana, el Garante per la protezione dei dati personali (garanteprivacy.it).",
          "laiive no toma por sí solo ninguna decisión sobre ti. Lo que guardas en tu cuenta solo influye en tus propias respuestas.",
        ],
      },
      {
        title: "Cambios",
        body: [
          "Si cambiamos algo que te importa, lo decimos al principio de esta página antes de que empiece.",
        ],
      },
    ],
  },

  it: {
    title: "Privacy",
    changed: (day) => `Ultima modifica: ${day}`,
    intro:
      "laiive ti dice che musica dal vivo c'è stasera. Questa pagina spiega che cosa conserviamo su di te, perché, per quanto tempo e come farlo cancellare.",
    sections: [
      {
        title: "In breve",
        body: [
          [
            "Puoi usare la chat senza un account e senza condividere dove sei.",
            "Conserviamo le chat per 90 giorni, per vedere dove laiive ha sbagliato. Le poche che studiamo le conserviamo fino a un anno.",
            "Niente pubblicità, niente tracciatori, niente cookie. Non vendiamo mai i tuoi dati.",
            "Scrivi a hola@laiive.com e cancelliamo quello che abbiamo su di te.",
          ],
        ],
      },
      {
        title: "Chi è il responsabile",
        body: [
          "laiive.com, in Italia, è titolare del trattamento dei tuoi dati. Per qualsiasi cosa su questa pagina, scrivi a hola@laiive.com.",
        ],
      },
      {
        title: "Quando usi la chat, conserviamo",
        body: [
          [
            "Quello che scrivi e quello che laiive risponde, con l'ora, la tua lingua e il tuo fuso orario. Se hai fatto l'accesso, annotiamo anche il tuo account.",
            "Un numero casuale per ogni chat, per poterne leggere insieme i messaggi.",
            "Dove sei, solo se il browser te lo chiede e dici di sì. Lo arrotondiamo a circa 100 metri, lo usiamo per trovare quello che hai vicino e lo conserviamo con il tuo messaggio.",
            "Il tuo pollice in su o in giù, e il motivo se lo scrivi.",
          ],
          "Se parli invece di scrivere, trasformiamo la registrazione in testo e non conserviamo la registrazione.",
          "Leggiamo alcune chat per vedere dove laiive ha sbagliato. Una domanda a cui ha risposto male può diventare un test, riscritta in modo che nessuno sia riconoscibile. Per favore, non scrivere nulla che non vorresti farci leggere.",
        ],
      },
      {
        title: "Quando hai un account, conserviamo",
        body: [
          [
            "Il tuo indirizzo email, il tuo nome se lo dai e la tua password in una forma che nessuno può leggere. Se accedi con Google, Google ci dà il tuo nome, il tuo indirizzo email e un link alla tua foto.",
            "La tua lingua, e la tua città, i tuoi posti abituali e la musica che ti piace, se li compili. Le serate che salvi.",
            "L'ora, l'indirizzo IP e il browser di ogni accesso, per sicurezza.",
          ],
        ],
      },
      {
        title: "Quando pubblichi serate, conserviamo anche",
        body: [
          [
            "Il nome, il tipo, l'indirizzo, il sito, il telefono e l'email della tua organizzazione. Le persone della stessa organizzazione vedono i nomi delle altre. Se inviti qualcuno, conserviamo l'indirizzo email che scrivi.",
            "Quello che ci scrivi per pubblicare una serata, e chi ha cambiato che cosa in una scheda. Leggiamo locandine, documenti e registrazioni, e non conserviamo i file.",
          ],
          "Le serate che pubblichi e le foto che aggiungi sono pubbliche.",
        ],
      },
      {
        title: "Se suoni, gestisci un locale o organizzi serate",
        body: [
          "Raccogliamo i nomi di artisti, locali e organizzatori da pagine e post pubblici, come i calendari dei locali e i siti di biglietti, e da chi pubblica qui le proprie serate. Se qualcosa su di te è sbagliato, o non vuoi comparire, scrivici.",
        ],
      },
      {
        title: "Perché possiamo farlo",
        body: [
          [
            "Per risponderti e gestire il tuo account: ce lo hai chiesto tu, e non possiamo farlo senza questi dati (nelle parole della legge, un contratto).",
            "Per usare la tua posizione: hai detto di sì nel tuo browser. Puoi ripensarci lì in qualsiasi momento.",
            "Per correggere le risposte sbagliate, fermare gli abusi e mostrare serate pubbliche: il nostro legittimo interesse, come lo chiama la legge. Puoi opporti.",
          ],
        ],
      },
      {
        title: "Chi altro li tratta",
        body: [
          "Queste aziende lavorano per noi:",
          [
            "Supabase conserva gli account, le chat e le serate salvate, a Francoforte, in Germania.",
            "Neo4j conserva l'elenco di serate, locali e artisti. Riceve il posto di cui chiedi e, quando la condividi, la tua posizione arrotondata, per trovare quello che hai vicino. Non sa chi lo chiede.",
            "Fly.io fa girare i nostri server, a Francoforte.",
            "Cloudflare consegna il sito.",
            "OpenAI e Anthropic sono l'IA. Anthropic capisce che cosa stai chiedendo. OpenAI scrive le risposte, trasforma la voce in testo e legge le locandine. Ricevono quello che scrivi, gli ultimi messaggi della stessa chat, e i posti e la musica del tuo account. Non ricevono il tuo nome, il tuo indirizzo email né la tua posizione, solo il fatto che ne hai condivisa una. Le serate vicino a te possono comunque dire loro in che zona sei. Non addestrano i loro modelli con nulla di tutto questo. OpenAI può conservarlo fino a 30 giorni, per controllare gli abusi.",
            "OpenStreetMap cerca i posti che nomini. Non sa chi lo chiede.",
            "OpenFreeMap disegna la mappa. Quando apri la mappa, vede il tuo indirizzo IP e la zona che guardi.",
            "Google, solo se accedi con Google.",
            "Piensa Solutions ospita la nostra casella di posta, se ci scrivi.",
          ],
          "Alcune sono negli Stati Uniti. Lavorano con le clausole contrattuali tipo dell'Unione europea o con il quadro UE-USA per la protezione dei dati (Data Privacy Framework). Non diamo i tuoi dati a nessun altro, a meno che la legge ce lo imponga.",
        ],
      },
      {
        title: "Per quanto tempo li conserviamo",
        body: [
          [
            "Chat e risposte: 90 giorni. Quelle con un pollice in giù, e quelle che scegliamo per controllare una risposta: un anno.",
            "Quello che scrivi per pubblicare una serata: 90 giorni. Se non è stato possibile pubblicarla, o era già in elenco: un anno.",
            "Il tuo indirizzo IP: un minuto, per limitare quanto in fretta può chiedere una persona. Dopo, solo come codice, per due giorni.",
            "Il tuo account, con i suoi accessi: finché non ci chiedi di cancellarlo.",
            "L'indirizzo email di una persona che hai invitato e che non si è mai unita: fino a 90 giorni dopo la fine dell'invito.",
            "Le serate che pubblichi: finché sono in elenco.",
          ],
        ],
      },
      {
        title: "Nel tuo browser",
        body: [
          "laiive non usa cookie. È il tuo browser a ricordare la tua lingua, chiaro o scuro, elenco o mappa, l'ultima posizione che hai condiviso, che hai fatto l'accesso e che hai già visto il video per i promoter. Se ti registri come promoter, ricorda anche il tuo indirizzo email finché non torni dall'email di conferma. La chat sparisce quando chiudi la scheda. Puoi cancellare tutto nelle impostazioni del browser.",
        ],
      },
      {
        title: "I tuoi diritti",
        body: [
          "Puoi chiederci una copia di quello che abbiamo su di te, e chiederci di correggerlo, cancellarlo o smettere di usarlo. Scrivi a hola@laiive.com, dall'indirizzo email del tuo account se ne hai uno. Rispondiamo entro un mese.",
          "Una chat senza account non porta nessun nome. Dicci il giorno, l'ora e che cosa hai scritto, e la cerchiamo.",
          "Se la nostra risposta non ti basta, puoi fare reclamo all'autorità per la protezione dei dati del tuo paese. La nostra è quella italiana, il Garante per la protezione dei dati personali (garanteprivacy.it).",
          "laiive non prende da solo nessuna decisione su di te. Quello che salvi nel tuo account influisce solo sulle tue risposte.",
        ],
      },
      {
        title: "Modifiche",
        body: [
          "Se cambiamo qualcosa che ti riguarda davvero, lo diciamo in cima a questa pagina prima che cominci.",
        ],
      },
    ],
  },

  ca: {
    title: "Privacitat",
    changed: (day) => `Últim canvi: ${day}`,
    intro:
      "laiive et diu quina música en directe hi ha aquesta nit. Aquesta pàgina explica què guardem sobre tu, per què, durant quant de temps i com demanar que ho esborrem.",
    sections: [
      {
        title: "En poques paraules",
        body: [
          [
            "Pots fer servir el xat sense compte i sense compartir on ets.",
            "Guardem els xats 90 dies, per veure en què s'ha equivocat laiive. Els pocs que estudiem els guardem fins a un any.",
            "Sense anuncis, sense rastrejadors, sense galetes. No venem mai les teves dades.",
            "Escriu a hola@laiive.com i esborrem el que tenim sobre tu.",
          ],
        ],
      },
      {
        title: "Qui n'és el responsable",
        body: [
          "laiive.com, a Itàlia, és responsable de les teves dades. Per a qualsevol cosa d'aquesta pàgina, escriu a hola@laiive.com.",
        ],
      },
      {
        title: "Quan fas servir el xat, guardem",
        body: [
          [
            "El que escrius i el que laiive respon, amb l'hora, el teu idioma i la teva zona horària. Si has iniciat la sessió, anotem també el teu compte.",
            "Un número a l'atzar per a cada xat, per poder llegir-ne els missatges junts.",
            "On ets, només si el navegador t'ho pregunta i dius que sí. Ho arrodonim a uns 100 metres, ho fem servir per trobar el que tens a prop i ho guardem amb el teu missatge.",
            "El teu polze amunt o avall, i el motiu si l'escrius.",
          ],
          "Si parles en comptes d'escriure, passem la gravació a text i no guardem la gravació.",
          "Llegim alguns xats per veure en què ha fallat laiive. Una pregunta mal resposta pot convertir-se en una prova, reescrita perquè ningú no pugui ser reconegut. Si us plau, no escriguis res que no vulguis que llegim.",
        ],
      },
      {
        title: "Quan tens un compte, guardem",
        body: [
          [
            "El teu correu electrònic, el teu nom si el dones i la teva contrasenya en una forma que ningú no pot llegir. Si entres amb Google, Google ens dona el teu nom, el teu correu i un enllaç a la teva foto.",
            "El teu idioma, i la teva ciutat, els teus llocs habituals i la música que t'agrada, si els omples. Les nits que deses.",
            "L'hora, l'adreça IP i el navegador de cada inici de sessió, per seguretat.",
          ],
        ],
      },
      {
        title: "Quan publiques nits, guardem també",
        body: [
          [
            "El nom, el tipus, l'adreça, el web, el telèfon i el correu de la teva organització. Les persones d'una mateixa organització veuen els noms de les altres. Si convides algú, guardem el correu que escrius.",
            "El que ens escrius per publicar una nit, i qui ha canviat què en una fitxa. Llegim cartells, documents i gravacions, i no guardem els fitxers.",
          ],
          "Les nits que publiques i les fotos que afegeixes són públiques.",
        ],
      },
      {
        title: "Si toques, portes una sala o organitzes nits",
        body: [
          "Recollim els noms d'artistes, sales i organitzadors de pàgines i publicacions públiques, com les agendes de les sales i els webs d'entrades, i de qui publica aquí les seves nits. Si alguna cosa sobre tu està malament, o no vols sortir-hi, escriu-nos.",
        ],
      },
      {
        title: "Per què ho podem fer",
        body: [
          [
            "Per respondre't i portar el teu compte: ens ho has demanat, i no ho podem fer sense aquestes dades (en paraules de la llei, un contracte).",
            "Per fer servir la teva posició: vas dir que sí al navegador. Ho pots retirar allà quan vulguis.",
            "Per corregir respostes equivocades, aturar els abusos i mostrar nits públiques: el nostre interès legítim, com en diu la llei. T'hi pots oposar.",
          ],
        ],
      },
      {
        title: "Qui més les tracta",
        body: [
          "Aquestes empreses treballen per a nosaltres:",
          [
            "Supabase guarda els comptes, els xats i les nits desades, a Frankfurt, Alemanya.",
            "Neo4j guarda la llista de nits, sales i artistes. Rep el lloc pel qual preguntes i, quan la comparteixes, la teva posició arrodonida, per trobar el que tens a prop. No sap qui ho pregunta.",
            "Fly.io fa funcionar els nostres servidors, a Frankfurt.",
            "Cloudflare lliura el web.",
            "OpenAI i Anthropic són la IA. Anthropic entén què estàs demanant. OpenAI escriu les respostes, passa la veu a text i llegeix els cartells. Reben el que escrius, els últims missatges del mateix xat, i els llocs i la música del teu compte. No reben el teu nom, el teu correu ni la teva posició, només que n'has compartit una. Les nits que tens a prop els poden indicar igualment en quina zona ets. No entrenen els seus models amb res d'això. OpenAI ho pot guardar fins a 30 dies, per comprovar si hi ha abusos.",
            "OpenStreetMap busca els llocs que anomenes. No sap qui ho pregunta.",
            "OpenFreeMap dibuixa el mapa. Quan obres el mapa, veu la teva adreça IP i la zona que mires.",
            "Google, només si entres amb Google.",
            "Piensa Solutions allotja la nostra bústia, si ens escrius.",
          ],
          "Algunes són als Estats Units. Treballen amb les clàusules contractuals tipus de la Unió Europea o amb el Marc de Privacitat de Dades UE-EUA. No donem les teves dades a ningú més, tret que la llei ens hi obligui.",
        ],
      },
      {
        title: "Quant de temps les guardem",
        body: [
          [
            "Xats i respostes: 90 dies. Els que tenen un polze avall, i els que triem per revisar una resposta: un any.",
            "El que escrius per publicar una nit: 90 dies. Si no s'ha pogut publicar, o ja era a la llista: un any.",
            "La teva adreça IP: un minut, per limitar com de ràpid pot preguntar una persona. Després, només com un codi, durant dos dies.",
            "El teu compte, amb els seus inicis de sessió: fins que ens demanis esborrar-lo.",
            "El correu d'algú que vas convidar i que no s'hi ha unit mai: fins a 90 dies després que acabi la invitació.",
            "Les nits que publiques: mentre siguin a la llista.",
          ],
        ],
      },
      {
        title: "Al teu navegador",
        body: [
          "laiive no posa galetes. És el teu navegador qui recorda el teu idioma, clar o fosc, llista o mapa, l'última posició que vas compartir, que has iniciat la sessió i que ja has vist el vídeo per a promotors. Si et registres com a promotor, recorda també el teu correu fins que tornes des del correu de confirmació. El xat desapareix quan tanques la pestanya. Ho pots esborrar tot a la configuració del navegador.",
        ],
      },
      {
        title: "Els teus drets",
        body: [
          "Ens pots demanar una còpia del que tenim sobre tu, i demanar-nos que ho corregim, ho esborrem o deixem de fer-ho servir. Escriu a hola@laiive.com, des del correu del teu compte si en tens un. Responem en un mes com a màxim.",
          "Un xat sense compte no porta cap nom. Digue'ns el dia, l'hora i què vas escriure, i el busquem.",
          "Si la nostra resposta no et convenç, pots reclamar davant l'autoritat de protecció de dades del teu país. La nostra és la italiana, el Garante per la protezione dei dati personali (garanteprivacy.it).",
          "laiive no pren cap decisió sobre tu tot sol. El que deses al teu compte només influeix en les teves pròpies respostes.",
        ],
      },
      {
        title: "Canvis",
        body: [
          "Si canviem alguna cosa que t'importa, ho diem al principi d'aquesta pàgina abans que comenci.",
        ],
      },
    ],
  },

  fr: {
    title: "Confidentialité",
    changed: (day) => `Dernière modification : ${day}`,
    intro:
      "laiive te dit quels concerts il y a ce soir. Cette page explique ce que nous gardons sur toi, pourquoi, pendant combien de temps, et comment le faire supprimer.",
    sections: [
      {
        title: "En bref",
        body: [
          [
            "Tu peux utiliser le chat sans compte, et sans partager où tu es.",
            "Nous gardons les chats 90 jours, pour voir où laiive s'est trompé. Les quelques-uns que nous étudions, nous les gardons jusqu'à un an.",
            "Pas de publicité, pas de traceurs, pas de cookies. Nous ne vendons jamais tes données.",
            "Écris à hola@laiive.com et nous supprimons ce que nous avons sur toi.",
          ],
        ],
      },
      {
        title: "Qui est responsable",
        body: [
          "laiive.com, en Italie, est responsable de tes données. Pour toute question sur cette page, écris à hola@laiive.com.",
        ],
      },
      {
        title: "Quand tu utilises le chat, nous gardons",
        body: [
          [
            "Ce que tu écris et ce que laiive répond, avec l'heure, ta langue et ton fuseau horaire. Si tu es connecté, nous notons aussi ton compte.",
            "Un numéro au hasard pour chaque chat, pour pouvoir lire ses messages ensemble.",
            "Où tu es, seulement si ton navigateur te le demande et que tu dis oui. Nous l'arrondissons à environ 100 mètres, nous l'utilisons pour trouver ce qui est près de toi, et nous le gardons avec ton message.",
            "Ton pouce en haut ou en bas, et ta raison si tu en écris une.",
          ],
          "Si tu parles au lieu d'écrire, nous transformons l'enregistrement en texte et ne gardons pas l'enregistrement.",
          "Nous lisons quelques chats pour voir où laiive s'est trompé. Une question à laquelle il a mal répondu peut devenir un test, réécrite pour que personne ne soit reconnaissable. S'il te plaît, n'écris rien que tu ne voudrais pas nous laisser lire.",
        ],
      },
      {
        title: "Quand tu as un compte, nous gardons",
        body: [
          [
            "Ton adresse e-mail, ton nom si tu en donnes un, et ton mot de passe sous une forme que personne ne peut lire. Si tu te connectes avec Google, Google nous donne ton nom, ton adresse e-mail et un lien vers ta photo.",
            "Ta langue, et ta ville, tes lieux habituels et la musique que tu aimes, si tu les remplis. Les soirées que tu enregistres.",
            "L'heure, l'adresse IP et le navigateur de chaque connexion, pour la sécurité.",
          ],
        ],
      },
      {
        title: "Quand tu publies des soirées, nous gardons aussi",
        body: [
          [
            "Le nom, le type, l'adresse, le site, le téléphone et l'e-mail de ton organisation. Les personnes d'une même organisation voient les noms des autres. Si tu invites quelqu'un, nous gardons l'adresse e-mail que tu écris.",
            "Ce que tu nous écris pour publier une soirée, et qui a changé quoi sur une fiche. Nous lisons les affiches, les documents et les enregistrements, et ne gardons pas les fichiers.",
          ],
          "Les soirées que tu publies et les photos que tu ajoutes sont publiques.",
        ],
      },
      {
        title: "Si tu joues, tiens une salle ou organises des soirées",
        body: [
          "Nous recueillons les noms d'artistes, de salles et d'organisateurs sur des pages et des publications publiques, comme les agendas des salles et les sites de billetterie, et auprès de ceux qui publient leurs soirées ici. Si quelque chose sur toi est faux, ou si tu ne veux pas apparaître, écris-nous.",
        ],
      },
      {
        title: "Pourquoi nous en avons le droit",
        body: [
          [
            "Pour te répondre et gérer ton compte : tu nous l'as demandé, et nous ne pouvons pas le faire sans ces données (dans les mots de la loi, un contrat).",
            "Pour utiliser ta position : tu as dit oui dans ton navigateur. Tu peux revenir dessus au même endroit à tout moment.",
            "Pour corriger les mauvaises réponses, arrêter les abus et montrer des soirées publiques : notre intérêt légitime, comme dit la loi. Tu peux t'y opposer.",
          ],
        ],
      },
      {
        title: "Qui d'autre les traite",
        body: [
          "Ces entreprises travaillent pour nous :",
          [
            "Supabase garde les comptes, les chats et les soirées enregistrées, à Francfort, en Allemagne.",
            "Neo4j garde la liste des soirées, des salles et des artistes. Il reçoit le lieu que tu demandes et, quand tu la partages, ta position arrondie, pour trouver ce qui est près de toi. Il ne sait pas qui demande.",
            "Fly.io fait tourner nos serveurs, à Francfort.",
            "Cloudflare livre le site.",
            "OpenAI et Anthropic sont l'IA. Anthropic comprend ce que tu demandes. OpenAI écrit les réponses, transforme la voix en texte et lit les affiches. Elles reçoivent ce que tu écris, les derniers messages du même chat, et les lieux et la musique de ton compte. Elles ne reçoivent ni ton nom, ni ton adresse e-mail, ni ta position, seulement le fait que tu en as partagé une. Les soirées près de toi peuvent quand même leur indiquer dans quelle zone tu es. Elles n'entraînent leurs modèles sur rien de tout cela. OpenAI peut le garder jusqu'à 30 jours, pour vérifier les abus.",
            "OpenStreetMap cherche les lieux que tu nommes. Il ne sait pas qui demande.",
            "OpenFreeMap dessine la carte. Quand tu ouvres la carte, il voit ton adresse IP et la zone que tu regardes.",
            "Google, seulement si tu te connectes avec Google.",
            "Piensa Solutions héberge notre boîte mail, si tu nous écris.",
          ],
          "Certaines sont aux États-Unis. Elles travaillent selon les clauses contractuelles types de l'Union européenne ou le cadre de protection des données UE-États-Unis (Data Privacy Framework). Nous ne donnons tes données à personne d'autre, sauf si la loi nous y oblige.",
        ],
      },
      {
        title: "Combien de temps nous les gardons",
        body: [
          [
            "Chats et réponses : 90 jours. Ceux avec un pouce en bas, et ceux que nous choisissons pour vérifier une réponse : un an.",
            "Ce que tu écris pour publier une soirée : 90 jours. Si elle n'a pas pu être publiée, ou était déjà dans la liste : un an.",
            "Ton adresse IP : une minute, pour limiter la vitesse à laquelle une personne peut demander. Ensuite, seulement sous forme de code, pendant deux jours.",
            "Ton compte, avec ses connexions : jusqu'à ce que tu nous demandes de le supprimer.",
            "L'adresse e-mail d'une personne que tu as invitée et qui n'est jamais venue : jusqu'à 90 jours après la fin de l'invitation.",
            "Les soirées que tu publies : tant qu'elles sont dans la liste.",
          ],
        ],
      },
      {
        title: "Dans ton navigateur",
        body: [
          "laiive ne pose pas de cookies. C'est ton navigateur qui se souvient de ta langue, du mode clair ou sombre, de la liste ou de la carte, de la dernière position que tu as partagée, de ta connexion, et du fait que tu as vu la vidéo pour les promoteurs. Si tu t'inscris comme promoteur, il se souvient aussi de ton adresse e-mail jusqu'à ton retour depuis l'e-mail de confirmation. Le chat disparaît quand tu fermes l'onglet. Tu peux tout effacer dans les réglages de ton navigateur.",
        ],
      },
      {
        title: "Tes droits",
        body: [
          "Tu peux nous demander une copie de ce que nous avons sur toi, et nous demander de le corriger, de le supprimer ou d'arrêter de l'utiliser. Écris à hola@laiive.com, depuis l'adresse e-mail de ton compte si tu en as un. Nous répondons dans un délai d'un mois.",
          "Un chat sans compte ne porte aucun nom. Dis-nous le jour, l'heure et ce que tu as écrit, et nous le cherchons.",
          "Si notre réponse ne te suffit pas, tu peux faire une réclamation auprès de l'autorité de protection des données de ton pays. La nôtre est celle de l'Italie, le Garante per la protezione dei dati personali (garanteprivacy.it).",
          "laiive ne prend aucune décision sur toi tout seul. Ce que tu enregistres dans ton compte n'influence que tes propres réponses.",
        ],
      },
      {
        title: "Modifications",
        body: [
          "Si nous changeons quelque chose qui compte pour toi, nous le disons en haut de cette page avant que cela commence.",
        ],
      },
    ],
  },
};
