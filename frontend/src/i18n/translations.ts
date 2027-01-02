import type { GenreFamily } from "@/lib/genreFamily";

export type Language = 'en' | 'es' | 'it' | 'ca' | 'fr';

/** Every field of an EventDraft the form renders, in form order. */
export type DraftFieldKey =
  | 'name'
  | 'artists'
  | 'start_at'
  | 'venue'
  | 'address'
  | 'city'
  | 'price_min'
  | 'price_max'
  | 'price_currency'
  | 'genre'
  | 'ticket_url'
  | 'description';

export interface Translations {
  map: {
    /** The accessible name of the map itself. */
    region: string;
    legend: string;
    /** No WebGL (an old in-app browser): an answer, not an apology. */
    unsupported: string;
    /** Under the map before any tap: the list there is the tapped point's nights. */
    tapPoint: string;
    /** The colour families on the map (lib/genreFamily.ts). */
    families: Record<GenreFamily, string>;
  };
  chat: {
    placeholder: string;
    statusReading: string;
    statusSearching: string;
    /** Sent verbatim, so these are queries in the reader's language, not labels. */
    examples: string[];
    /** Under the chips, for a reader who is not a promoter: the ask, then the link to /promote. */
    promoteAsk: string;
    promoteCta: string;
    statusWriting: string;
    rateLimited: string;
    rateLimitedAnon: string; // markdown, links to /auth
    dailyLimit: string;
    dailyLimitAnon: string; // markdown, links to /auth
    sessionExpired: string; // markdown, links to /auth
    /** The line above a card that arrived by a shared link (laiive.com/?event=<uid>). */
    shared: string;
    genericError: string;
    /** The events database is down (Aura paused): an outage, said as one. */
    graphUnavailable: string;
    /** The model that reads the question did not answer. */
    questionUnread: string;
    /** The reply broke; it may follow cards or half a sentence, so it fits both. */
    replyFailed: string;
    stop: string;
    send: string;
    feedbackUp: string;
    feedbackDown: string;
    feedbackReasonPlaceholder: string;
    feedbackThanks: string;
    /** "show 10 more": the next page of cards under an answer, an action chip. */
    showMore: (next: number) => string;
    /** Under a list too long to browse: the count, and how to narrow it. */
    manyResults: (total: string) => string;
    /** "use my location": under a reply that needed the asker's position and
     *  had none, and the once-per-session offer under the first answer. */
    shareLocation: string;
    /** The browser said no: blocked in settings, or the ask timed out. */
    locationDenied: string;
    /** Chip under an answer that reached only a few km: sent as the next message. */
    lookFurther: (km: number) => string;
    /** The follow-up chips above the message box (chat/followUpRules.ts). Sent verbatim,
     * like the examples, so each is a question in the reader's language. */
    followUps: {
      /** The row's name for a screen reader; never sent. */
      label: string;
      tonight: string;
      tomorrow: string;
      saturday: string;
      free: string;
      others: string;
      anyGenre: string;
      nextDays: string;
      genre: (genre: string) => string;
    };
    /** The header toggle, an icon and this word: the same answer as a map; aria-pressed says which. */
    mapView: string;
    /** The List/Map segmented switch (spec §4). */
    viewList: string;
    viewMap: string;
    /** The line above the cards: "2 events", "50+ events". */
    resultCount: (total: string) => string;
    /** The sheet's close: back from a tapped night to the answer. */
    close: string;
    /** Under the map: the answer's events that have no coordinates. */
    withoutPlace: (count: number) => string;
  };
  auth: {
    signInTitle: string;
    /** The consumer sign-in's title; the pro door keeps signInTitle. */
    welcomeBack: string;
    signUpTitle: string;
    displayNamePlaceholder: string;
    emailPlaceholder: string;
    passwordPlaceholder: string;
    signIn: string;
    signUp: string;
    or: string;
    google: string;
    toSignUp: string;
    toSignIn: string;
    withoutAccount: string;
    checkInbox: string;
    /** The OAuth waiting room. */
    finishing: string;
    /** The promoter door only. */
    /** The row landed, the token did not — see becomePromoter. */
    promoterSessionStale: string;
    failed: string;
    googleFailed: string;
    proInvite: string;
    proCta: string;
  };
  account: {
    back: string;
    title: string;
    you: string;
    displayName: string;
    displayNamePlaceholder: string;
    language: string;
    /** Light, dark or the phone's (owner, 2026-10-28). Kept in this browser. */
    appearance: string;
    appearanceLight: string;
    appearanceDark: string;
    appearanceSystem: string;
    save: string;
    promoter: string;
    /** Same section, shown to an account that is not a promoter yet. */
    becomePromoter: string;
    becomePromoterCta: string;
    becamePromoter: string;
    profileSaved: string;
    saveFailed: string;
    /** The places the chat keeps in mind (docs/plans/done/user-places.md). */
    places: string;
    homePlace: string;
    homePlacePlaceholder: string;
    usualPlaces: string;
    usualPlacesPlaceholder: string;
    interests: string;
    interestsPlaceholder: string;
  };
  org: {
    back: string;
    title: string;
    /** Shown to a pro account that belongs to no organization yet. */
    noneTitle: string;
    noneNote: string;
    kind: string;
    kindVenue: string;
    kindArtist: string;
    kindPromoter: string;
    kindAgency: string;
    name: string;
    namePlaceholder: string;
    /** The person's relation to the organisation — context for a reviewer, not a permission. */
    relation: string;
    relationPlaceholder: string;
    relationOwner: string;
    relationEmployee: string;
    relationFreelance: string;
    relationMember: string;
    /** Under website / phone / email: what they are for. */
    evidenceHint: string;
    address: string;
    eventsAll: (total: number) => string;
    website: string;
    phone: string;
    contactEmail: string;
    create: string;
    save: string;
    saved: string;
    saveFailed: string;
    /** The organisation page's four tabs. */
    tabs: { org: string; scenes: string; artists: string; events: string };
    readOnlyNote: string;
    claimsNone: string;
    eventsNone: string;
    editEvent: string;
    editCancel: string;
    capacity: (n: number) => string;
    /** The venue and artist edit form's fields. */
    venueType: string;
    capacityField: string;
    description: string;
    genres: string;
    genresPlaceholder: string;
    entitySaved: string;
    /** The photo row of the venue and artist form. */
    photo: string;
    photoRemove: string;
    photoTooLarge: string;
    pending: string;
    verified: string;
    withdraw: string;
    withdrawn: string;
    searchVenue: string;
    searchArtist: string;
    searchNote: string;
    searchPlaceholder: string;
    searchNone: string;
    claim: string;
    claimDone: (name: string) => string;
    claimFailed: string;
    claimConflict: string;
    claimMissing: string;
    rosterTitle: string;
    seatOwner: string;
    seatAdmin: string;
    seatMember: string;
    /** Inviting somebody, and the pending invitations already out. */
    inviteTitle: string;
    /** aria-label for the (i) that discloses inviteNote. */
    inviteWhat: string;
    /** Says the link has to be sent by hand — there is no mail provider. */
    inviteNote: string;
    inviteEmail: string;
    inviteSend: string;
    invitePending: string;
    inviteCopy: string;
    inviteCopied: string;
    inviteCopyFailed: string;
    inviteRevoke: string;
    inviteRevoked: string;
    inviteRevokeFailed: string;
    /** Shown once, with the only readable copy of the link. */
    inviteReady: (email: string) => string;
    inviteExpires: (date: string) => string;
    inviteFailed: string;
    inviteConflict: string;
    legacySearch: string;
    /** The 3-question start: what you are, what it is called, where. */
    askArtist: string;
    askPromoter: string;
    askVenue: string;
    askOther: string;
    nameAny: string;
    nameArtist: string;
    namePromoter: string;
    nameVenue: string;
    nameAgency: string;
    cityQuestion: string;
    cityPlaceholder: string;
    next: string;
    /** What the name match found, and the way to ask in. */
    matchTitle: string;
    orgExists: (name: string) => string;
    askJoin: string;
    isThisYou: string;
    thatsMe: string;
    runBy: (org: string) => string;
    askJoinThem: string;
    noneOfThese: string;
    joinSent: string;
    joinWaiting: string;
    joinOwnInstead: string;
    joinFailed: string;
    /** The roster's side: requests waiting, roles, leaving. */
    joinRequestsTitle: string;
    joinAccept: string;
    joinDecline: string;
    joinAccepted: string;
    joinDeclined: string;
    joinDecideFailed: string;
    role: string;
    roleSaved: string;
    leave: string;
    left: string;
    remove: string;
    removed: string;
    lastOwnerNote: string;
    secondOwnerNudge: string;
  };
  /** The page an invitation link lands on. */
  invite: {
    joining: string;
    welcome: string;
    alreadyIn: string;
    staleSession: string;
    unknown: string;
    spent: string;
    expired: string;
    failed: string;
    leave: string;
  };
  pro: {
    /** aria-label on the header control naming which org a publish is filed against. */
    publishingAs: string;
    needsPro: string;
    signInLink: string;
    onboardingVideo: string;
    onboardingDismiss: string;
    statusExtracting: string;
    readingFile: (name: string) => string;
    listeningTo: (name: string) => string;
    /** The day's ceilings: the chat's, what is still possible with a form open, the files'. */
    dailyLimit: string;
    dailyLimitForm: string;
    dailyLimitFiles: string;
    tooSlow: string;
    tooLong: string;
    /** The chat's line when the form came and the reply did not. */
    formReady: string;
    notPromoter: string;
    genericError: string;
    couldNotRead: string;
    published: (name: string) => string;
    publishedMarker: (name: string, k: number, n: number) => string;
    walkComplete: (n: number) => string;
    alreadyExists: string;
    alreadyYours: string; // markdown, links to /pro/org
    nextEvent: string;
    closeForm: string;
    /** Sent as the promoter's line, like publishedMarker. */
    skippedMarker: (name: string, k: number, n: number) => string;
    publishFailed: string;
    eventOf: (k: number, n: number) => string;
    attach: string;
    send: string;
    placeholder: string;
  };
  form: {
    title: string;
    stillNeeded: (n: number) => string;
    labels: Record<DraftFieldKey, string>;
    /** Beside "starts at", which holds the day: an event may come with a day and no hour. */
    hour: string;
    missingPlaceholder: string;
    /** Heading over the list of values the correction layer changed. */
    correctedTitle: string;
    /** Marks a field the chat asked a question about. */
    checkThis: string;
    ticketNoteAria: string;
    ticketNote: string;
    ticketInvalid: string;
    publish: string;
    publishing: string;
    /** Edit-mode labels: the same form, reused for an owner's edit. */
    editTitle: string;
    saveChanges: string;
    savingChanges: string;
    fillHint: (fields: string) => string;
    addArtist: string;
    removeArtist: string;
    artistPlaceholder: string;
    addressOnFile: string;
    venueSuggestionsAria: string;
    /** The festival or series a night is part of: a name and a kind. */
    groupLabel: string;
    groupPlaceholder: string;
    groupKind: string;
    groupKinds: Record<string, string>;
  };
  cards: {
    free: string;
    readMore: string;
    less: string;
    /** The way there, in the read-more text; the card has no map of its own. */
    openMaps: string;
    /** In its place when the listing named no venue, or only the town. */
    noDirections: string;
    /** The night's page on the web, under the directions in the read-more:
     * the ticket link when there is one, else the listing it was read off. */
    source: string;
    save: string;
    saved: string;
    webTitle: string;
    /** In white under the red line: what a verified night is. Keeps the words
     * LAIIVE PRO, which the card turns into the cyan link to a pro account. */
    webVerifiedNote: string;
    webAria: string;
    verifiedAria: string;
    verifiedTitle: string;
    /** After the date when the listing gave no start time. */
    timeUnknown: string;
    /** Event formats by slug (laiive_shared.normalize.EVENT_FORMATS). "concert"
     * and "other" are not shown, so they have no entry. */
    formats: Record<string, string>;
    share: string;
    /** The price chip when the listing gave no price. */
    priceNa: string;
    /** The time column when the listing gave no start time; must fit 48px. */
    tbc: string;
    /** The expanded card's detail labels and its primary action. */
    genre: string;
    lineup: string;
    about: string;
    directions: string;
    /** The ticket link's pill, and in its place when the night has none. */
    tickets: string;
    noTickets: string;
    /** The label over the other nights the same day: "also Friday nearby". */
    alsoNearby: (weekday: string) => string;
    /** Instagram has no share link, so the label says what the tap really does. */
    shareInstagram: string;
    shareMore: string;
    shareCopy: string;
    shareCopied: string;
    sharePaste: string;
    shareCopyFailed: string;
  };
  /** The saved list. Named apart from menu.saved, which is the way in. */
  savedPage: {
    title: string;
    empty: string;
    emptyHint: string;
    upcoming: string;
    past: string;
    failed: string;
    retry: string;
    back: string;
  };
  menu: {
    saved: string;
    settings: string;
    pro: string;
    toLaiive: string;
    print: string;
    privacy: string;
    signOut: string;
    signIn: string;
    aria: string;
  };
  voice: {
    speak: string;
    stop: string;
    denied: string;
    nothing: string;
    failed: string;
    /** Plain text, shown in a toast. */
    dailyLimit: string;
    dailyLimitAnon: string;
  };
  notFound: {
    back: string;
  };
  /** /promote: how an event gets on laiive, in three steps, for a reader who is not a promoter yet. */
  promote: {
    title: string;
    step1: string;
    photo: string;
    audio: string;
    text: string;
    step2: string;
    step3: string;
  };
  print: {
    lead: string;
    preview: string;
    download: string;
    also: string;
    contents: string;
  };
}

export const translations: Record<Language, Translations> = {
  en: {
    map: {
      region: "Map of the events",
      legend: "Genres",
      unsupported: "This browser can't draw the map. The list still works.",
      tapPoint: "Tap a point to see what's on there.",
      // Short, so the legend's plate stays a plate (owner, 2026-10-15).
      families: { electronic: "Electronic", hiphop: "Hip-hop & R&B", rock: "Rock & Punk", world: "World & Latin", jazz: "Jazz & Soul", folk: "Folk & Pop", classical: "Classical", other: "Other" },
    },
    chat: {
      placeholder: "search your event here…",
      statusReading: "reading your question…",
      statusSearching: "searching for events…",
      // One per city the weekly searches fill (owner, 2026-12-25): Madrid tonight,
      // Barcelona and San Francisco a weekend, Milano and Lisboa a week, Bergamo
      // open. Marseille, Torino and London had a chip until then. The city names
      // are the graph's own in every language, because the chips are sent verbatim.
      examples: [
        "concerts tonight in Madrid",
        "concerts this weekend in Barcelona",
        "concerts in Milano next week",
        "what's on in Bergamo?",
        "concerts in Lisboa this week",
        "concerts this weekend in San Francisco",
      ],
      promoteAsk: "do you promote live music? are you a musician?",
      promoteCta: "click here",
      statusWriting: "writing…",
      rateLimited: "You are sending requests a little fast — give it a minute.",
      rateLimitedAnon: "That's the free quota for now. [Sign in →](/auth) for a higher limit.",
      dailyLimit: "That's all for today. Come back tomorrow.",
      dailyLimitAnon: "That's all the free questions for today. [Sign in →](/auth) to keep going.",
      sessionExpired: "Your session expired. [Sign in again →](/auth)",
      shared: "Someone sent you this night.",
      genericError: "Something went wrong.",
      graphUnavailable: "I can't reach the events list right now. Try again in a few minutes.",
      questionUnread: "I couldn't read your question just now. Try again in a moment.",
      replyFailed: "I couldn't finish my reply. Any events shown still stand; try again in a moment.",
      stop: "Stop",
      send: "Send",
      feedbackUp: "Helpful",
      feedbackDown: "Not helpful",
      feedbackReasonPlaceholder: "What went wrong? (optional)",
      feedbackThanks: "Thanks for the feedback",
      showMore: (next) => `show ${next} more`,
      manyResults: (total) =>
        `${total} events found. Narrow it down by genre, start time or distance for a shorter list.`,
      shareLocation: "use my location",
      locationDenied: "Your browser did not share the location. Type your city or town instead.",
      lookFurther: (km) => `Look up to ${km} km`,
      followUps: {
        label: "suggestions",
        tonight: "only tonight",
        tomorrow: "only tomorrow",
        saturday: "only this Saturday",
        free: "only free ones",
        others: "show me other ones",
        anyGenre: "any genre",
        nextDays: "in the next 30 days",
        genre: (genre) => `only ${genre}`,
      },
      mapView: "map mode",
      viewList: "List",
      viewMap: "Map",
      resultCount: (total) => (total === "1" ? "1 event" : `${total} events`),
      close: "close",
      withoutPlace: (count) =>
        `${count} ${count === 1 ? "event" : "events"} without a place on the map`,
    },
    auth: {
      signInTitle: "sign in",
      welcomeBack: "welcome back",
      signUpTitle: "create an account",
      displayNamePlaceholder: "display name (optional)",
      emailPlaceholder: "email",
      passwordPlaceholder: "password", // pragma: allowlist secret
      signIn: "sign in",
      signUp: "sign up",
      or: "or",
      google: "continue with google",
      toSignUp: "no account? sign up",
      toSignIn: "already have an account? sign in",
      withoutAccount: "continue without an account →",
      checkInbox: "Check your inbox to confirm the address, then sign in.",
      finishing: "finishing sign-in…",
      promoterSessionStale: "You're a promoter now, but this session is still the old one — sign in again to open pro.",
      failed: "Authentication failed",
      googleFailed: "Google sign-in failed",
      proInvite: "promoter, musician, venue owner?",
      proCta: "sign up free as a pro: your concerts go straight on laiive and show up first →",
    },
    account: {
      back: "back",
      title: "account",
      you: "you",
      displayName: "display name",
      displayNamePlaceholder: "how we greet you",
      language: "language",
      appearance: "appearance",
      appearanceLight: "light",
      appearanceDark: "dark",
      appearanceSystem: "system",
      save: "save",
      promoter: "promoter",
      becomePromoter: "publish your own nights",
      becomePromoterCta: "become a promoter",
      becamePromoter: "you're a promoter now — publishing is open",
      profileSaved: "profile saved",
      saveFailed: "could not save",
      places: "your places",
      homePlace: "home place",
      homePlacePlaceholder: "a town, e.g. Bergamo",
      usualPlaces: "usual places",
      usualPlacesPlaceholder: "up to five towns, separated by commas",
      interests: "music you like",
      interestsPlaceholder: "genres separated by commas, e.g. techno, jazz",
    },
    org: {
      back: 'back',
      title: 'your organisation',
      noneTitle: 'tell us who you are',
      noneNote:
        'An organisation is the venue, band, promoter or agency you act for. It owns what you publish and decides who can edit it.',
      kind: 'kind',
      kindVenue: 'venue',
      kindArtist: 'artist',
      kindPromoter: 'promoter',
      kindAgency: 'management / agency',
      name: 'name',
      namePlaceholder: 'Sala Apolo',
      relation: 'your part in it',
      relationPlaceholder: 'choose…',
      relationOwner: 'owner',
      relationEmployee: 'employee',
      relationFreelance: 'freelance',
      relationMember: 'member',
      evidenceHint: 'Website and contacts are what a reviewer checks when a claim is reviewed.',
      address: 'address',
      eventsAll: (total: number) => `all ${total}`,
      website: 'website',
      phone: 'phone',
      contactEmail: 'contact email',
      create: 'create organisation',
      save: 'save',
      saved: 'organisation saved',
      saveFailed: 'could not save that',
      tabs: { org: 'organisation', scenes: 'scenes', artists: 'artists', events: 'events' },
      readOnlyNote: 'only owners and admins can change these.',
      claimsNone: 'nothing yet.',
      eventsNone: 'nothing published yet.',
      editEvent: 'edit',
      editCancel: 'cancel',
      capacity: (n: number) => `capacity ${n}`,
      venueType: 'type of venue',
      capacityField: 'capacity',
      description: 'description',
      genres: 'genres',
      genresPlaceholder: 'jazz, funk, …',
      entitySaved: 'saved',
      photo: 'photo',
      photoRemove: 'remove photo',
      photoTooLarge: 'that photo is over 2 MB',
      pending: 'in review',
      verified: 'verified',
      withdraw: 'stop managing',
      withdrawn: 'no longer managing that',
      searchVenue: 'add a venue',
      searchArtist: 'add an artist',
      searchNote: 'Adding one says you speak for it. We check that before it shows as verified.',
      searchPlaceholder: 'search by name…',
      searchNone: 'nothing by that name.',
      claim: 'add',
      claimDone: (name: string) => `${name} added`,
      claimFailed: 'could not record that',
      claimConflict: 'that one is already yours',
      claimMissing: 'we could not find that one',
      rosterTitle: 'who is in it',
      seatOwner: 'owner',
      seatAdmin: 'admin',
      seatMember: 'member',
      inviteTitle: 'invite member',
      inviteWhat: 'what happens when you invite somebody',
      inviteNote:
        'You get a link to send them yourself. It works once, for that address only, and lasts 14 days.',
      inviteEmail: 'their email',
      inviteSend: 'make a link',
      invitePending: 'waiting to be accepted',
      inviteCopy: 'copy link',
      inviteCopied: 'link copied',
      inviteCopyFailed: 'could not copy it — select the link and copy it by hand',
      inviteRevoke: 'cancel',
      inviteRevoked: 'invitation cancelled',
      inviteRevokeFailed: 'could not cancel that',
      inviteReady: (email: string) => `link ready for ${email} — copy it now, it is shown once`,
      inviteExpires: (date: string) => `expires ${date}`,
      inviteFailed: 'could not create that invitation',
      inviteConflict: 'that address already has an invitation waiting',
      legacySearch: 'find it',
      askArtist: 'a musician',
      askPromoter: 'a promoter',
      askVenue: 'a venue',
      askOther: 'other (agency, label, collective…)',
      nameAny: 'what is it called?',
      nameArtist: 'your band is called',
      namePromoter: 'your company is called',
      nameVenue: 'your venue is called',
      nameAgency: 'your organisation is called',
      cityQuestion: 'where are you based?',
      cityPlaceholder: 'Barcelona',
      next: 'continue',
      matchTitle: 'already on laiive?',
      orgExists: (name: string) => `«${name}» is already an organisation on laiive`,
      askJoin: 'ask to join it',
      isThisYou: 'is this you?',
      thatsMe: "that's me",
      runBy: (org: string) => `already run by «${org}»`,
      askJoinThem: 'ask to join them',
      noneOfThese: 'none of these, mine is new',
      joinSent: 'request sent',
      joinWaiting: 'Your request to join is waiting for their answer. You are in as soon as they accept.',
      joinOwnInstead: 'create your own instead',
      joinFailed: 'could not send that request',
      joinRequestsTitle: 'asking to join',
      joinAccept: 'accept',
      joinDecline: 'decline',
      joinAccepted: 'they are in',
      joinDeclined: 'request declined',
      joinDecideFailed: 'could not record that',
      role: 'role',
      roleSaved: 'role saved',
      leave: 'leave',
      left: 'you left the organisation',
      remove: 'remove',
      removed: 'seat removed',
      lastOwnerNote: 'Make somebody else an owner before you leave.',
      secondOwnerNudge: 'Add a second owner so the organisation is never locked.',
    },
    invite: {
      joining: 'joining',
      welcome: "you're in",
      alreadyIn: 'you were already in this organisation',
      staleSession: 'You are in, but this browser needs a moment. Sign out and back in.',
      unknown: 'This invitation link is not valid. Ask whoever sent it for a new one.',
      spent: 'This invitation has already been used.',
      expired: 'This invitation has expired. Ask whoever sent it for a new one.',
      failed: 'Something went wrong accepting that invitation.',
      leave: 'go to laiive',
    },
    pro: {
      publishingAs: "publishing as",
      needsPro: "Publishing events needs a pro account.",
      signInLink: "sign in →",
      onboardingVideo: "How publishing works on laiive, in four steps",
      onboardingDismiss: "don't show this again",
      statusExtracting: "reading what you sent…",
      readingFile: (name) => `reading ${name}…`,
      listeningTo: (name) => `listening to ${name} (its first 90 seconds)…`,
      dailyLimit: "That's all the messages for today. Come back tomorrow.",
      dailyLimitForm: "You can still fill in the form and publish it.",
      dailyLimitFiles: "That's all the files for today. You can still type the details.",
      tooSlow: "That took too long. Try again, or send a smaller part.",
      tooLong: "That is too much for one message. Send it in smaller parts.",
      formReady: "The form is up to date. Check the marked fields, then publish it.",
      notPromoter: "Your account is not a pro account yet.",
      genericError: "Something went wrong",
      couldNotRead: "Could not read that file",
      published: (name) => `Published — ${name} is live`,
      publishedMarker: (name, k, n) => `Published "${name}" (event ${k} of ${n}).`,
      walkComplete: (n) =>
        n > 1
          ? `All ${n} events are live on laiive. Send another listing whenever you're ready.`
          : `Your event is live on laiive. Send another listing whenever you're ready.`,
      alreadyExists: "That event is already on laiive.",
      alreadyYours: "You already published this event. To change it, go to [your organisation](/pro/org).",
      nextEvent: "go to the next event",
      closeForm: "close this form",
      skippedMarker: (name, k, n) => `"${name}" was already on laiive, so I skipped it (event ${k} of ${n}).`,
      publishFailed: "Could not publish",
      eventOf: (k, n) => `event ${k} of ${n}`,
      attach: "Attach a flyer, document or recording",
      send: "Send",
      placeholder: "artist, venue, date, price…",
    },
    form: {
      title: "event details",
      stillNeeded: (n) => `${n} still needed`,
      labels: {
        name: "event name",
        artists: "artists",
        start_at: "starts at",
        venue: "venue",
        address: "address",
        city: "city",
        price_min: "price from",
        price_max: "price to",
        price_currency: "currency",
        genre: "genre",
        ticket_url: "ticket link",
        description: "description",
      },
      missingPlaceholder: "the assistant could not find this",
      hour: "hour",
      correctedTitle: "corrected — change anything that looks wrong",
      checkThis: "check this",
      ticketNoteAria: "about the ticket link",
      ticketNote:
        "laiive does not sell tickets yet — this link sends people straight to wherever you already sell them. Ticketing here is on its way.",
      ticketInvalid: "that does not look like a web address",
      publish: "publish to laiive",
      publishing: "publishing…",
      editTitle: "edit event",
      saveChanges: "save changes",
      savingChanges: "saving…",
      fillHint: (fields) => `fill ${fields} — by typing here or just telling the assistant`,
      addArtist: "+ add artist",
      removeArtist: "remove artist",
      artistPlaceholder: "artist or band name",
      addressOnFile: "on file at laiive",
      venueSuggestionsAria: "venues laiive already knows",
      groupLabel: "part of a festival or series",
      groupPlaceholder: "empty for a single night",
      groupKind: "kind",
      groupKinds: { festival: "festival", town_celebration: "town celebration", convention: "convention", distributed_festival: "festival in several towns", season: "season or series", other: "other" },
    },
    cards: {
      free: "free",
      readMore: "+ read more",
      less: "− less",
      openMaps: "directions on Google Maps",
      noDirections: "no directions found",
      source: "source",
      save: "save",
      saved: "saved",
      webAria: "Where did this come from?",
      verifiedAria: "Who confirmed this?",
      verifiedTitle:
        "Confirmed by a promoter of this event, from their own account — the times, the price and the door are as they entered them.",
      webTitle: "ATTENTION: this event is not verified, it comes from an internet search. Date and time can be wrong.",
      webVerifiedNote: "Events published from a LAIIVE PRO account are shown first and as verified.",
      timeUnknown: "time tbc",
      formats: { "dj-set": "DJ set", festival: "festival", party: "party", workshop: "workshop", tribute: "tribute", "jam-session": "jam session", "open-mic": "open mic", brunch: "brunch", theatre: "theatre" },
      share: "share",
      priceNa: "n/a",
      tbc: "tbc",
      genre: "genre",
      lineup: "line-up",
      about: "about",
      directions: "Directions",
      tickets: "Tickets",
      noTickets: "link not available",
      alsoNearby: (weekday) => `also ${weekday} nearby`,
      shareInstagram: "copy and open Instagram",
      shareMore: "more ways to share",
      shareCopy: "copy",
      shareCopied: "link copied",
      sharePaste: "Copied — paste it in your chat or post.",
      shareCopyFailed: "could not copy it — select the link and copy it by hand",
    },
    savedPage: {
      title: "saved",
      empty: "Nothing saved yet.",
      emptyHint: "Save a card and it waits for you here.",
      upcoming: "coming up",
      past: "already happened",
      failed: "could not load your saved events",
      retry: "try again",
      back: "back",
    },
    menu: {
      privacy: "privacy",
      signOut: "sign out",
      signIn: "sign in",
      settings: "settings",
      pro: "laiive pro",
      toLaiive: "back to laiive",
      saved: "saved",
      print: "print kit",
      aria: "Account menu",
    },
    voice: {
      speak: "Speak instead of typing",
      stop: "Stop and transcribe",
      denied: "Microphone permission denied",
      nothing: "Nothing came through — say it again",
      failed: "Transcription failed",
      dailyLimit: "That's all the recordings for today. You can still type.",
      dailyLimitAnon: "That's all the free recordings for today. Sign in to keep going, or type.",
    },
    notFound: {
      back: "back to the chat →",
    },
    promote: {
      title: "publish an event in 3 steps",
      step1: "upload your event",
      photo: "a photo of your poster",
      audio: "a voice note",
      text: "a written text",
      step2: "complete the form and check it",
      step3: "press publish",
    },
    print: {
      lead: "put laiive on your door. posters, flyers and stickers with a QR code to laiive.com, for the print shop or your printer at home.",
      preview: "the posters in the kit",
      download: "download the kit",
      also: "also in",
      contents: "inside: 9 posters, one question each · 9 lips posters with no words · QR and lips stickers · A6 flyers · A3 to A6 · a folder for the print shop with bleed and crop marks, one for home printing at exact size · a note for the print shop",
    },
  },
  es: {
    map: {
      region: "Mapa de los eventos",
      legend: "Géneros",
      unsupported: "Este navegador no puede dibujar el mapa. La lista sigue funcionando.",
      tapPoint: "Toca un punto para ver qué hay allí.",
      families: { electronic: "Electrónica", hiphop: "Hip-hop y R&B", rock: "Rock y punk", world: "World y latino", jazz: "Jazz y soul", folk: "Folk y pop", classical: "Clásica", other: "Otros" },
    },
    chat: {
      placeholder: "busca tu evento aquí…",
      statusReading: "leyendo tu pregunta…",
      statusSearching: "buscando eventos…",
      examples: [
        "conciertos esta noche en Madrid",
        "conciertos este fin de semana en Barcelona",
        "conciertos en Milano la semana que viene",
        "¿qué hay en Bergamo?",
        "conciertos en Lisboa esta semana",
        "conciertos este fin de semana en San Francisco",
      ],
      promoteAsk: "¿promueves música en directo? ¿eres músico?",
      promoteCta: "pulsa aquí",
      statusWriting: "escribiendo…",
      rateLimited: "Estás enviando mensajes muy rápido — dale un minuto.",
      rateLimitedAnon: "Ese es el límite gratuito por ahora. [Inicia sesión →](/auth) para un límite mayor.",
      dailyLimit: "Eso es todo por hoy. Vuelve mañana.",
      dailyLimitAnon: "Se acabaron las preguntas gratuitas de hoy. [Inicia sesión →](/auth) para seguir.",
      sessionExpired: "Tu sesión ha caducado. [Vuelve a iniciar sesión →](/auth)",
      shared: "Te han enviado este evento.",
      genericError: "Algo ha ido mal.",
      graphUnavailable: "Ahora mismo no puedo consultar los eventos. Prueba de nuevo en unos minutos.",
      questionUnread: "No he podido leer tu pregunta. Prueba de nuevo en un momento.",
      replyFailed: "No he podido terminar la respuesta. Los eventos que veas siguen siendo válidos; prueba de nuevo en un momento.",
      stop: "Detener",
      send: "Enviar",
      feedbackUp: "Útil",
      feedbackDown: "No útil",
      feedbackReasonPlaceholder: "¿Qué ha fallado? (opcional)",
      feedbackThanks: "Gracias por tu opinión",
      showMore: (next) => `ver ${next} más`,
      manyResults: (total) =>
        `${total} eventos encontrados. Afina por género, hora de inicio o distancia para una lista más corta.`,
      shareLocation: "usar mi ubicación",
      locationDenied: "Tu navegador no compartió la ubicación. Escribe tu ciudad o pueblo.",
      lookFurther: (km) => `Buscar hasta ${km} km`,
      followUps: {
        label: "sugerencias",
        tonight: "solo esta noche",
        tomorrow: "solo mañana",
        saturday: "solo este sábado",
        free: "solo los gratuitos",
        others: "enséñame otros",
        anyGenre: "cualquier género",
        nextDays: "en los próximos 30 días",
        genre: (genre) => `solo ${genre}`,
      },
      mapView: "modo mapa",
      viewList: "Lista",
      viewMap: "Mapa",
      resultCount: (total) => (total === "1" ? "1 evento" : `${total} eventos`),
      close: "cerrar",
      withoutPlace: (count) =>
        `${count} evento${count === 1 ? "" : "s"} sin lugar en el mapa`,
    },
    auth: {
      signInTitle: "inicia sesión",
      welcomeBack: "hola de nuevo",
      signUpTitle: "crea una cuenta",
      displayNamePlaceholder: "nombre visible (opcional)",
      emailPlaceholder: "email",
      passwordPlaceholder: "contraseña", // pragma: allowlist secret
      signIn: "inicia sesión",
      signUp: "regístrate",
      or: "o",
      google: "continúa con google",
      toSignUp: "¿sin cuenta? regístrate",
      toSignIn: "¿ya tienes cuenta? inicia sesión",
      withoutAccount: "continúa sin cuenta →",
      checkInbox: "Revisa tu correo para confirmar la dirección y luego inicia sesión.",
      finishing: "completando el inicio de sesión…",
      promoterSessionStale: "Ya eres promotor, pero esta sesión sigue siendo la anterior — vuelve a iniciar sesión para abrir pro.",
      failed: "No se pudo iniciar sesión",
      googleFailed: "No se pudo iniciar sesión con Google",
      proInvite: "¿promotor, músico, dueño de una sala?",
      proCta: "regístrate gratis como pro y tus conciertos entran directos en laiive y se muestran en primera línea →",
    },
    account: {
      back: "atrás",
      title: "cuenta",
      you: "tú",
      displayName: "nombre visible",
      displayNamePlaceholder: "cómo te saludamos",
      language: "idioma",
      appearance: "apariencia",
      appearanceLight: "claro",
      appearanceDark: "oscuro",
      appearanceSystem: "sistema",
      save: "guardar",
      promoter: "promotor",
      becomePromoter: "publica tus propias noches",
      becomePromoterCta: "hazte promotor",
      becamePromoter: "ya eres promotor — puedes publicar",
      profileSaved: "perfil guardado",
      saveFailed: "no se pudo guardar",
      places: "tus lugares",
      homePlace: "lugar de casa",
      homePlacePlaceholder: "una ciudad, p. ej. Bergamo",
      usualPlaces: "lugares habituales",
      usualPlacesPlaceholder: "hasta cinco ciudades, separadas por comas",
      interests: "música que te gusta",
      interestsPlaceholder: "géneros separados por comas, p. ej. techno, jazz",
    },
    org: {
      back: 'atrás',
      title: 'tu organización',
      noneTitle: 'dinos quién eres',
      noneNote:
        'Una organización es la sala, la banda, la promotora o la agencia por la que actúas. Es dueña de lo que publicas y decide quién puede editarlo.',
      kind: 'tipo',
      kindVenue: 'sala',
      kindArtist: 'artista',
      kindPromoter: 'promotor',
      kindAgency: 'management / agencia',
      name: 'nombre',
      namePlaceholder: 'Sala Apolo',
      relation: 'tu vínculo',
      relationPlaceholder: 'elige…',
      relationOwner: 'propietario/a',
      relationEmployee: 'empleado/a',
      relationFreelance: 'freelance',
      relationMember: 'miembro',
      evidenceHint: 'La web y los contactos son lo que revisamos cuando verificamos una reclamación.',
      address: 'dirección',
      eventsAll: (total: number) => `los ${total}`,
      website: 'web',
      phone: 'teléfono',
      contactEmail: 'email de contacto',
      create: 'crear organización',
      save: 'guardar',
      saved: 'organización guardada',
      saveFailed: 'no se pudo guardar',
      tabs: { org: 'organización', scenes: 'escenarios', artists: 'artistas', events: 'eventos' },
      readOnlyNote: 'solo propietarios y administradores pueden cambiarlos.',
      claimsNone: 'todavía nada.',
      eventsNone: 'aún no has publicado nada.',
      editEvent: 'editar',
      editCancel: 'cancelar',
      capacity: (n: number) => `aforo ${n}`,
      venueType: 'tipo de sala',
      capacityField: 'aforo',
      description: 'descripción',
      genres: 'géneros',
      genresPlaceholder: 'jazz, funk, …',
      entitySaved: 'guardado',
      photo: 'foto',
      photoRemove: 'quitar la foto',
      photoTooLarge: 'esa foto pasa de 2 MB',
      pending: 'en revisión',
      verified: 'verificado',
      withdraw: 'dejar de gestionar',
      withdrawn: 'ya no lo gestionas',
      searchVenue: 'añade una sala',
      searchArtist: 'añade un artista',
      searchNote:
        'Añadirlo significa que hablas por ello. Lo comprobamos antes de que aparezca como verificado.',
      searchPlaceholder: 'busca por nombre…',
      searchNone: 'nada con ese nombre.',
      claim: 'añadir',
      claimDone: (name: string) => `añadido: ${name}`,
      claimFailed: 'no se pudo registrar',
      claimConflict: 'ya es tuyo',
      claimMissing: 'no lo hemos encontrado',
      rosterTitle: 'quién está dentro',
      seatOwner: 'propietario',
      seatAdmin: 'administrador',
      seatMember: 'miembro',
      inviteTitle: 'invitar a un miembro',
      inviteWhat: 'qué pasa cuando invitas a alguien',
      inviteNote:
        'Recibes un enlace para enviárselo tú. Funciona una vez, solo para esa dirección, y dura 14 días.',
      inviteEmail: 'su email',
      inviteSend: 'crear enlace',
      invitePending: 'pendientes de aceptar',
      inviteCopy: 'copiar enlace',
      inviteCopied: 'enlace copiado',
      inviteCopyFailed: 'no se pudo copiar: selecciona el enlace y cópialo a mano',
      inviteRevoke: 'cancelar',
      inviteRevoked: 'invitación cancelada',
      inviteRevokeFailed: 'no se pudo cancelar',
      inviteReady: (email: string) =>
        `enlace listo para ${email}: cópialo ahora, solo se muestra una vez`,
      inviteExpires: (date: string) => `caduca el ${date}`,
      inviteFailed: 'no se pudo crear la invitación',
      inviteConflict: 'esa dirección ya tiene una invitación pendiente',
      legacySearch: 'buscarlo',
      askArtist: 'músico/a',
      askPromoter: 'promotor/a',
      askVenue: 'una sala',
      askOther: 'otra cosa (agencia, sello, colectivo…)',
      nameAny: '¿cómo se llama?',
      nameArtist: 'tu banda se llama',
      namePromoter: 'tu empresa se llama',
      nameVenue: 'tu sala se llama',
      nameAgency: 'tu organización se llama',
      cityQuestion: '¿dónde estáis?',
      cityPlaceholder: 'Barcelona',
      next: 'continuar',
      matchTitle: '¿ya está en laiive?',
      orgExists: (name: string) => `«${name}» ya es una organización en laiive`,
      askJoin: 'pedir unirme',
      isThisYou: '¿eres tú?',
      thatsMe: 'soy yo',
      runBy: (org: string) => `ya lo lleva «${org}»`,
      askJoinThem: 'pedir unirme a ellos',
      noneOfThese: 'ninguna de estas, la mía es nueva',
      joinSent: 'solicitud enviada',
      joinWaiting: 'Tu solicitud para unirte espera su respuesta. Estarás dentro en cuanto acepten.',
      joinOwnInstead: 'crear la mía en su lugar',
      joinFailed: 'no se pudo enviar la solicitud',
      joinRequestsTitle: 'piden unirse',
      joinAccept: 'aceptar',
      joinDecline: 'rechazar',
      joinAccepted: 'ya está dentro',
      joinDeclined: 'solicitud rechazada',
      joinDecideFailed: 'no se pudo registrar',
      role: 'rol',
      roleSaved: 'rol guardado',
      leave: 'salir',
      left: 'has salido de la organización',
      remove: 'quitar',
      removed: 'asiento retirado',
      lastOwnerNote: 'Nombra a otra persona propietaria antes de salir.',
      secondOwnerNudge: 'Añade una segunda persona propietaria para que la organización nunca quede bloqueada.',
    },
    invite: {
      joining: 'entrando',
      welcome: 'ya estás dentro',
      alreadyIn: 'ya estabas en esta organización',
      staleSession: 'Ya estás dentro, pero este navegador necesita un momento. Cierra sesión y vuelve a entrar.',
      unknown: 'Este enlace de invitación no es válido. Pide uno nuevo a quien te lo envió.',
      spent: 'Esta invitación ya se ha usado.',
      expired: 'Esta invitación ha caducado. Pide una nueva a quien te la envió.',
      failed: 'Algo salió mal al aceptar la invitación.',
      leave: 'ir a laiive',
    },
    pro: {
      publishingAs: "publicando como",
      needsPro: "Para publicar eventos necesitas una cuenta de promotor.",
      signInLink: "inicia sesión →",
      onboardingVideo: "Cómo se publica en laiive, en cuatro pasos",
      onboardingDismiss: "no volver a mostrar",
      statusExtracting: "leyendo lo que has enviado…",
      readingFile: (name) => `leyendo ${name}…`,
      listeningTo: (name) => `escuchando ${name} (los primeros 90 segundos)…`,
      dailyLimit: "No quedan más mensajes por hoy. Vuelve mañana.",
      dailyLimitForm: "Aún puedes rellenar el formulario y publicarlo.",
      dailyLimitFiles: "No quedan más archivos por hoy. Aún puedes escribir los datos.",
      tooSlow: "Ha tardado demasiado. Inténtalo de nuevo o envía una parte más pequeña.",
      tooLong: "Es demasiado para un solo mensaje. Envíalo en partes más pequeñas.",
      formReady: "El formulario está al día. Revisa los campos marcados y publícalo.",
      notPromoter: "Tu cuenta aún no es de promotor.",
      genericError: "Algo ha ido mal",
      couldNotRead: "No se pudo leer ese archivo",
      published: (name) => `Publicado — ${name} ya está en laiive`,
      publishedMarker: (name, k, n) => `He publicado "${name}" (evento ${k} de ${n}).`,
      walkComplete: (n) =>
        n > 1
          ? `Los ${n} eventos ya están en laiive. Envía otro listado cuando quieras.`
          : `Tu evento ya está en laiive. Envía otro listado cuando quieras.`,
      alreadyExists: "Ese evento ya está en laiive.",
      alreadyYours: "Ya has publicado este evento. Para cambiarlo, ve a [tu organización](/pro/org).",
      nextEvent: "pasar al siguiente evento",
      closeForm: "cerrar este formulario",
      skippedMarker: (name, k, n) => `"${name}" ya estaba en laiive y lo he saltado (evento ${k} de ${n}).`,
      publishFailed: "No se pudo publicar",
      eventOf: (k, n) => `evento ${k} de ${n}`,
      attach: "Adjunta un cartel, documento o grabación",
      send: "Enviar",
      placeholder: "artista, sala, fecha, precio…",
    },
    form: {
      title: "detalles del evento",
      stillNeeded: (n) => (n === 1 ? "falta 1" : `faltan ${n}`),
      labels: {
        name: "nombre del evento",
        artists: "artistas",
        start_at: "empieza",
        venue: "sala",
        address: "dirección",
        city: "ciudad",
        price_min: "precio desde",
        price_max: "precio hasta",
        price_currency: "moneda",
        genre: "género",
        ticket_url: "enlace de entradas",
        description: "descripción",
      },
      missingPlaceholder: "el asistente no pudo encontrarlo",
      hour: "hora",
      correctedTitle: "corregido — cambia lo que no cuadre",
      checkThis: "revisa esto",
      ticketNoteAria: "sobre el enlace de entradas",
      ticketNote:
        "laiive todavía no vende entradas — este enlace lleva directamente a donde ya las vendes. La venta aquí llegará.",
      ticketInvalid: "eso no parece una dirección web",
      publish: "publicar en laiive",
      publishing: "publicando…",
      editTitle: "editar evento",
      saveChanges: "guardar cambios",
      savingChanges: "guardando…",
      fillHint: (fields) => `rellena ${fields} — escribiendo aquí o diciéndoselo al asistente`,
      addArtist: "+ añadir artista",
      removeArtist: "quitar artista",
      artistPlaceholder: "nombre del artista o grupo",
      addressOnFile: "registrada en laiive",
      venueSuggestionsAria: "salas que laiive ya conoce",
      groupLabel: "parte de un festival o ciclo",
      groupPlaceholder: "vacío si es una noche suelta",
      groupKind: "tipo",
      groupKinds: { festival: "festival", town_celebration: "fiesta local", convention: "convención", distributed_festival: "festival en varias ciudades", season: "temporada o ciclo", other: "otro" },
    },
    cards: {
      free: "gratis",
      readMore: "+ leer más",
      less: "− menos",
      openMaps: "cómo llegar en Google Maps",
      noDirections: "no hemos encontrado cómo llegar",
      source: "fuente",
      save: "guardar",
      saved: "guardado",
      webAria: "¿De dónde sale esto?",
      verifiedAria: "¿Quién lo ha confirmado?",
      verifiedTitle:
        "Confirmado por un promotor de este evento, desde su propia cuenta: la hora, el precio y la puerta son los que él indicó.",
      webTitle: "ATENCIÓN: este evento no está verificado, viene de una búsqueda en internet. La fecha y la hora pueden estar mal.",
      webVerifiedNote: "Los eventos publicados desde una cuenta LAIIVE PRO se muestran primero y como verificados.",
      timeUnknown: "hora por confirmar",
      formats: { "dj-set": "DJ set", festival: "festival", party: "fiesta", workshop: "taller", tribute: "tributo", "jam-session": "jam session", "open-mic": "micro abierto", brunch: "brunch", theatre: "teatro" },
      share: "compartir",
      priceNa: "n/d",
      tbc: "p.c.",
      genre: "género",
      lineup: "cartel",
      about: "sobre",
      directions: "Cómo llegar",
      tickets: "Entradas",
      noTickets: "enlace no disponible",
      alsoNearby: (weekday) => `también el ${weekday} cerca`,
      shareInstagram: "copiar y abrir Instagram",
      shareMore: "más formas de compartir",
      shareCopy: "copiar",
      shareCopied: "enlace copiado",
      sharePaste: "Copiado: pégalo en tu chat o publicación.",
      shareCopyFailed: "no se pudo copiar: selecciona el enlace y cópialo a mano",
    },
    savedPage: {
      title: "guardados",
      empty: "Aún no has guardado nada.",
      emptyHint: "Guarda una tarjeta y te espera aquí.",
      upcoming: "próximos",
      past: "ya pasaron",
      failed: "no se pudieron cargar tus guardados",
      retry: "reintentar",
      back: "atrás",
    },
    menu: {
      privacy: "privacidad",
      signOut: "cerrar sesión",
      signIn: "inicia sesión",
      settings: "ajustes",
      pro: "laiive pro",
      toLaiive: "volver a laiive",
      saved: "guardados",
      print: "kit de impresión",
      aria: "Menú de cuenta",
    },
    voice: {
      speak: "Habla en vez de escribir",
      stop: "Para y transcribe",
      denied: "Sin permiso de micrófono",
      nothing: "No llegó nada — dilo otra vez",
      failed: "No se pudo transcribir",
      dailyLimit: "No quedan más grabaciones por hoy. Aún puedes escribir.",
      dailyLimitAnon: "Se acabaron las grabaciones gratuitas de hoy. Inicia sesión para seguir, o escribe.",
    },
    notFound: {
      back: "volver al chat →",
    },
    promote: {
      title: "publica un evento en 3 fases",
      step1: "sube tu evento",
      photo: "una foto de tu cartel",
      audio: "una nota de voz",
      text: "un texto escrito",
      step2: "completa el formulario y revísalo",
      step3: "pulsa publicar",
    },
    print: {
      lead: "pon laiive en tu puerta. pósteres, flyers y pegatinas con un código QR a laiive.com, para la imprenta o para tu impresora.",
      preview: "los pósteres del kit",
      download: "descargar el kit",
      also: "también en",
      contents: "dentro: 9 pósteres, una pregunta cada uno · 9 pósteres de labios sin palabras · pegatinas con QR y de labios · flyers A6 · de A3 a A6 · una carpeta para la imprenta con sangrado y marcas de corte, otra para imprimir en casa a tamaño exacto · una nota para la imprenta",
    },
  },
  it: {
    map: {
      region: "Mappa degli eventi",
      legend: "Generi",
      unsupported: "Questo browser non può disegnare la mappa. La lista funziona lo stesso.",
      tapPoint: "Tocca un punto per vedere cosa c'è lì.",
      families: { electronic: "Elettronica", hiphop: "Hip-hop e R&B", rock: "Rock e punk", world: "World e latino", jazz: "Jazz e soul", folk: "Folk e pop", classical: "Classica", other: "Altro" },
    },
    chat: {
      placeholder: "cerca il tuo evento qui…",
      statusReading: "leggo la tua domanda…",
      statusSearching: "cerco eventi…",
      examples: [
        "concerti stasera a Madrid",
        "concerti questo fine settimana a Barcelona",
        "concerti a Milano la settimana prossima",
        "cosa c'è a Bergamo?",
        "concerti a Lisboa questa settimana",
        "concerti questo fine settimana a San Francisco",
      ],
      promoteAsk: "promuovi musica dal vivo? sei un musicista?",
      promoteCta: "clicca qui",
      statusWriting: "scrivo…",
      rateLimited: "Stai inviando richieste un po' troppo in fretta — aspetta un minuto.",
      rateLimitedAnon: "Questo è il limite gratuito per ora. [Accedi →](/auth) per un limite più alto.",
      dailyLimit: "Per oggi è tutto. Torna domani.",
      dailyLimitAnon: "Le domande gratuite di oggi sono finite. [Accedi →](/auth) per continuare.",
      sessionExpired: "La tua sessione è scaduta. [Accedi di nuovo →](/auth)",
      shared: "Ti hanno mandato questa serata.",
      genericError: "Qualcosa è andato storto.",
      graphUnavailable: "Al momento non riesco a consultare gli eventi. Riprova tra qualche minuto.",
      questionUnread: "Non sono riuscito a leggere la tua domanda. Riprova tra un momento.",
      replyFailed: "Non sono riuscito a finire la risposta. Gli eventi che vedi restano validi; riprova tra un momento.",
      stop: "Interrompi",
      send: "Invia",
      feedbackUp: "Utile",
      feedbackDown: "Non utile",
      feedbackReasonPlaceholder: "Cosa non andava? (facoltativo)",
      feedbackThanks: "Grazie per il feedback",
      showMore: (next) => `mostra altri ${next}`,
      manyResults: (total) =>
        `${total} eventi trovati. Restringi per genere, orario di inizio o distanza per una lista più corta.`,
      shareLocation: "usa la mia posizione",
      locationDenied: "Il browser non ha condiviso la posizione. Scrivi la tua città o il tuo paese.",
      lookFurther: (km) => `Cerca fino a ${km} km`,
      followUps: {
        label: "suggerimenti",
        tonight: "solo stasera",
        tomorrow: "solo domani",
        saturday: "solo questo sabato",
        free: "solo quelli gratuiti",
        others: "mostrami altri",
        anyGenre: "qualsiasi genere",
        nextDays: "nei prossimi 30 giorni",
        // "soltanto", not "solo": the classifier read "solo jazz" as a solo
        // set, every time it was tried (2026-12-25).
        genre: (genre) => `soltanto ${genre}`,
      },
      mapView: "modalità mappa",
      viewList: "Lista",
      viewMap: "Mappa",
      resultCount: (total) => (total === "1" ? "1 evento" : `${total} eventi`),
      close: "chiudi",
      withoutPlace: (count) =>
        `${count} event${count === 1 ? "o" : "i"} senza un luogo sulla mappa`,
    },
    auth: {
      signInTitle: "accedi",
      welcomeBack: "ciao di nuovo",
      signUpTitle: "crea un account",
      displayNamePlaceholder: "nome visibile (opzionale)",
      emailPlaceholder: "email",
      passwordPlaceholder: "password", // pragma: allowlist secret
      signIn: "accedi",
      signUp: "registrati",
      or: "o",
      google: "continua con google",
      toSignUp: "niente account? registrati",
      toSignIn: "hai già un account? accedi",
      withoutAccount: "continua senza account →",
      checkInbox: "Controlla la tua casella per confermare l'indirizzo, poi accedi.",
      finishing: "completamento dell'accesso…",
      promoterSessionStale: "Ora sei un promoter, ma questa sessione è ancora quella vecchia — accedi di nuovo per aprire pro.",
      failed: "Autenticazione non riuscita",
      googleFailed: "Accesso con Google non riuscito",
      proInvite: "promoter, musicista, gestore di un locale?",
      proCta: "registrati gratis come pro: i tuoi concerti entrano dritti su laiive e si vedono in prima fila →",
    },
    account: {
      back: "indietro",
      title: "account",
      you: "tu",
      displayName: "nome visibile",
      displayNamePlaceholder: "come ti salutiamo",
      language: "lingua",
      appearance: "aspetto",
      appearanceLight: "chiaro",
      appearanceDark: "scuro",
      appearanceSystem: "sistema",
      save: "salva",
      promoter: "promoter",
      becomePromoter: "pubblica le tue serate",
      becomePromoterCta: "diventa promoter",
      becamePromoter: "ora sei un promoter — puoi pubblicare",
      profileSaved: "profilo salvato",
      saveFailed: "impossibile salvare",
      places: "i tuoi posti",
      homePlace: "posto di casa",
      homePlacePlaceholder: "una città, es. Bergamo",
      usualPlaces: "posti abituali",
      usualPlacesPlaceholder: "fino a cinque città, separate da virgole",
      interests: "musica che ti piace",
      interestsPlaceholder: "generi separati da virgole, es. techno, jazz",
    },
    org: {
      back: 'indietro',
      title: 'la tua organizzazione',
      noneTitle: 'dicci chi sei',
      noneNote:
        "Un'organizzazione è il locale, la band, il promoter o l'agenzia per cui agisci. Possiede ciò che pubblichi e decide chi può modificarlo.",
      kind: 'tipo',
      kindVenue: 'locale',
      kindArtist: 'artista',
      kindPromoter: 'promoter',
      kindAgency: 'management / agenzia',
      name: 'nome',
      namePlaceholder: 'Spazio 211',
      relation: 'il tuo legame',
      relationPlaceholder: 'scegli…',
      relationOwner: 'titolare',
      relationEmployee: 'dipendente',
      relationFreelance: 'freelance',
      relationMember: 'membro',
      evidenceHint: 'Sito e contatti sono ciò che controlliamo quando verifichiamo una rivendicazione.',
      address: 'indirizzo',
      eventsAll: (total: number) => `tutti e ${total}`,
      website: 'sito',
      phone: 'telefono',
      contactEmail: 'email di contatto',
      create: 'crea organizzazione',
      save: 'salva',
      saved: 'organizzazione salvata',
      saveFailed: 'non è stato possibile salvare',
      tabs: { org: 'organizzazione', scenes: 'scene', artists: 'artisti', events: 'eventi' },
      readOnlyNote: 'solo proprietari e amministratori possono modificarli.',
      claimsNone: 'ancora niente.',
      eventsNone: 'non hai ancora pubblicato niente.',
      editEvent: 'modifica',
      editCancel: 'annulla',
      capacity: (n: number) => `capienza ${n}`,
      venueType: 'tipo di locale',
      capacityField: 'capienza',
      description: 'descrizione',
      genres: 'generi',
      genresPlaceholder: 'jazz, funk, …',
      entitySaved: 'salvato',
      photo: 'foto',
      photoRemove: 'rimuovi la foto',
      photoTooLarge: 'quella foto supera i 2 MB',
      pending: 'in revisione',
      verified: 'verificato',
      withdraw: 'non gestire più',
      withdrawn: 'non lo gestisci più',
      searchVenue: 'aggiungi un locale',
      searchArtist: 'aggiungi un artista',
      searchNote:
        'Aggiungerlo significa che parli tu per quel nome. Lo controlliamo prima che risulti verificato.',
      searchPlaceholder: 'cerca per nome…',
      searchNone: 'niente con quel nome.',
      claim: 'aggiungi',
      claimDone: (name: string) => `aggiunto: ${name}`,
      claimFailed: 'non è stato possibile registrare',
      claimConflict: 'è già tuo',
      claimMissing: 'non lo abbiamo trovato',
      rosterTitle: 'chi ne fa parte',
      seatOwner: 'proprietario',
      seatAdmin: 'amministratore',
      seatMember: 'membro',
      inviteTitle: 'invita un membro',
      inviteWhat: 'cosa succede quando inviti qualcuno',
      inviteNote:
        'Ricevi un link da inviare tu. Funziona una volta sola, solo per quell’indirizzo, e dura 14 giorni.',
      inviteEmail: 'la sua email',
      inviteSend: 'crea un link',
      invitePending: 'in attesa di essere accettati',
      inviteCopy: 'copia il link',
      inviteCopied: 'link copiato',
      inviteCopyFailed: 'non si è potuto copiare: seleziona il link e copialo a mano',
      inviteRevoke: 'annulla',
      inviteRevoked: 'invito annullato',
      inviteRevokeFailed: 'non si è potuto annullare',
      inviteReady: (email: string) =>
        `link pronto per ${email}: copialo ora, si vede una volta sola`,
      inviteExpires: (date: string) => `scade il ${date}`,
      inviteFailed: 'non si è potuto creare l’invito',
      inviteConflict: 'quell’indirizzo ha già un invito in attesa',
      legacySearch: 'trovalo',
      askArtist: 'musicista',
      askPromoter: 'promoter',
      askVenue: 'un locale',
      askOther: 'altro (agenzia, etichetta, collettivo…)',
      nameAny: 'come si chiama?',
      nameArtist: 'la tua band si chiama',
      namePromoter: 'la tua società si chiama',
      nameVenue: 'il tuo locale si chiama',
      nameAgency: 'la tua organizzazione si chiama',
      cityQuestion: 'dove siete?',
      cityPlaceholder: 'Torino',
      next: 'continua',
      matchTitle: 'già su laiive?',
      orgExists: (name: string) => `«${name}» è già un’organizzazione su laiive`,
      askJoin: 'chiedi di entrare',
      isThisYou: 'sei tu?',
      thatsMe: 'sono io',
      runBy: (org: string) => `già gestito da «${org}»`,
      askJoinThem: 'chiedi di entrare con loro',
      noneOfThese: 'nessuna di queste, la mia è nuova',
      joinSent: 'richiesta inviata',
      joinWaiting: 'La tua richiesta di entrare aspetta la loro risposta. Sei dentro appena accettano.',
      joinOwnInstead: 'crea la tua invece',
      joinFailed: 'non si è potuto inviare la richiesta',
      joinRequestsTitle: 'chiedono di entrare',
      joinAccept: 'accetta',
      joinDecline: 'rifiuta',
      joinAccepted: 'è dentro',
      joinDeclined: 'richiesta rifiutata',
      joinDecideFailed: 'non si è potuto registrare',
      role: 'ruolo',
      roleSaved: 'ruolo salvato',
      leave: 'esci',
      left: 'sei uscito dall’organizzazione',
      remove: 'rimuovi',
      removed: 'posto rimosso',
      lastOwnerNote: 'Nomina un altro proprietario prima di uscire.',
      secondOwnerNudge: 'Aggiungi un secondo proprietario, così l’organizzazione non resta mai bloccata.',
    },
    invite: {
      joining: 'entrando',
      welcome: 'sei dentro',
      alreadyIn: 'eri già in questa organizzazione',
      staleSession: 'Sei dentro, ma questo browser ha bisogno di un momento. Esci e rientra.',
      unknown: 'Questo link di invito non è valido. Chiedine uno nuovo a chi te l’ha mandato.',
      spent: 'Questo invito è già stato usato.',
      expired: 'Questo invito è scaduto. Chiedine uno nuovo a chi te l’ha mandato.',
      failed: 'Qualcosa è andato storto accettando l’invito.',
      leave: 'vai a laiive',
    },
    pro: {
      publishingAs: "pubblichi come",
      needsPro: "Per pubblicare eventi serve un account promoter.",
      signInLink: "accedi →",
      onboardingVideo: "Come si pubblica su laiive, in quattro passaggi",
      onboardingDismiss: "non mostrare più",
      statusExtracting: "leggo quello che hai inviato…",
      readingFile: (name) => `leggo ${name}…`,
      listeningTo: (name) => `ascolto ${name} (i primi 90 secondi)…`,
      dailyLimit: "I messaggi di oggi sono finiti. Torna domani.",
      dailyLimitForm: "Puoi ancora compilare il modulo e pubblicarlo.",
      dailyLimitFiles: "I file di oggi sono finiti. Puoi ancora scrivere i dettagli.",
      tooSlow: "Ci è voluto troppo tempo. Riprova, o invia una parte più piccola.",
      tooLong: "È troppo per un solo messaggio. Invialo in parti più piccole.",
      formReady: "Il modulo è aggiornato. Controlla i campi segnati e pubblicalo.",
      notPromoter: "Il tuo account non è ancora un account promoter.",
      genericError: "Qualcosa è andato storto",
      couldNotRead: "Impossibile leggere quel file",
      published: (name) => `Pubblicato — ${name} è online`,
      publishedMarker: (name, k, n) => `Ho pubblicato "${name}" (evento ${k} di ${n}).`,
      walkComplete: (n) =>
        n > 1
          ? `Tutti e ${n} gli eventi sono online su laiive. Invia un altro elenco quando vuoi.`
          : `Il tuo evento è online su laiive. Invia un altro elenco quando vuoi.`,
      alreadyExists: "Quell'evento è già su laiive.",
      alreadyYours: "Hai già pubblicato questo evento. Per cambiarlo, vai alla [tua organizzazione](/pro/org).",
      nextEvent: "vai al prossimo evento",
      closeForm: "chiudi questo modulo",
      skippedMarker: (name, k, n) => `"${name}" era già su laiive e l'ho saltato (evento ${k} di ${n}).`,
      publishFailed: "Impossibile pubblicare",
      eventOf: (k, n) => `evento ${k} di ${n}`,
      attach: "Allega un volantino, un documento o una registrazione",
      send: "Invia",
      placeholder: "artista, locale, data, prezzo…",
    },
    form: {
      title: "dettagli dell'evento",
      stillNeeded: (n) => (n === 1 ? "ne manca 1" : `ne mancano ${n}`),
      labels: {
        name: "nome dell'evento",
        artists: "artisti",
        start_at: "inizia",
        venue: "locale",
        address: "indirizzo",
        city: "città",
        price_min: "prezzo da",
        price_max: "prezzo fino a",
        price_currency: "valuta",
        genre: "genere",
        ticket_url: "link biglietti",
        description: "descrizione",
      },
      missingPlaceholder: "l'assistente non è riuscito a trovarlo",
      hour: "ora",
      correctedTitle: "corretto — cambia quello che non torna",
      checkThis: "controlla questo",
      ticketNoteAria: "informazioni sul link dei biglietti",
      ticketNote:
        "laiive non vende ancora biglietti — questo link porta direttamente dove li vendi già. La vendita qui arriverà.",
      ticketInvalid: "non sembra un indirizzo web",
      publish: "pubblica su laiive",
      publishing: "pubblico…",
      editTitle: "modifica evento",
      saveChanges: "salva modifiche",
      savingChanges: "salvataggio…",
      fillHint: (fields) => `completa ${fields} — scrivendo qui o dicendolo all'assistente`,
      addArtist: "+ aggiungi artista",
      removeArtist: "rimuovi artista",
      artistPlaceholder: "nome dell'artista o del gruppo",
      addressOnFile: "registrato su laiive",
      venueSuggestionsAria: "locali che laiive già conosce",
      groupLabel: "parte di un festival o rassegna",
      groupPlaceholder: "vuoto se è una serata singola",
      groupKind: "tipo",
      groupKinds: { festival: "festival", town_celebration: "festa cittadina", convention: "convention", distributed_festival: "festival in più città", season: "stagione o rassegna", other: "altro" },
    },
    cards: {
      free: "gratis",
      readMore: "+ leggi di più",
      less: "− meno",
      openMaps: "indicazioni su Google Maps",
      noDirections: "indicazioni non trovate",
      source: "fonte",
      save: "salva",
      saved: "salvato",
      webAria: "Da dove arriva?",
      verifiedAria: "Chi lo ha confermato?",
      verifiedTitle:
        "Confermato da un promoter di questo evento, dal suo account: orario, prezzo e ingresso sono quelli che ha inserito.",
      webTitle: "ATTENZIONE: questo evento non è verificato, viene da una ricerca su internet. Data e ora possono essere sbagliate.",
      webVerifiedNote: "Gli eventi pubblicati da un account LAIIVE PRO sono mostrati per primi e come verificati.",
      timeUnknown: "orario da confermare",
      formats: { "dj-set": "DJ set", festival: "festival", party: "festa", workshop: "workshop", tribute: "tributo", "jam-session": "jam session", "open-mic": "open mic", brunch: "brunch", theatre: "teatro" },
      share: "condividi",
      priceNa: "n/d",
      tbc: "t.b.d.",
      genre: "genere",
      lineup: "line-up",
      about: "info",
      directions: "Indicazioni",
      tickets: "Biglietti",
      noTickets: "link non disponibile",
      alsoNearby: (weekday) => `anche ${weekday} qui vicino`,
      shareInstagram: "copia e apri Instagram",
      shareMore: "altri modi per condividere",
      shareCopy: "copia",
      shareCopied: "link copiato",
      sharePaste: "Copiato: incollalo nella chat o nel post.",
      shareCopyFailed: "non si è potuto copiare: seleziona il link e copialo a mano",
    },
    savedPage: {
      title: "salvati",
      empty: "Non hai ancora salvato niente.",
      emptyHint: "Salva una scheda e ti aspetta qui.",
      upcoming: "in arrivo",
      past: "già passati",
      failed: "non è stato possibile caricare i salvati",
      retry: "riprova",
      back: "indietro",
    },
    menu: {
      privacy: "privacy",
      signOut: "esci",
      signIn: "accedi",
      settings: "impostazioni",
      pro: "laiive pro",
      toLaiive: "torna a laiive",
      saved: "salvati",
      print: "kit di stampa",
      aria: "Menu account",
    },
    voice: {
      speak: "Parla invece di scrivere",
      stop: "Ferma e trascrivi",
      denied: "Permesso microfono negato",
      nothing: "Non è arrivato nulla — dillo di nuovo",
      failed: "Trascrizione non riuscita",
      dailyLimit: "Le registrazioni di oggi sono finite. Puoi ancora scrivere.",
      dailyLimitAnon: "Le registrazioni gratuite di oggi sono finite. Accedi per continuare, o scrivi.",
    },
    notFound: {
      back: "torna alla chat →",
    },
    promote: {
      title: "pubblica un evento in 3 fasi",
      step1: "carica il tuo evento",
      photo: "una foto della tua locandina",
      audio: "un messaggio vocale",
      text: "un testo scritto",
      step2: "completa il modulo e controllalo",
      step3: "premi pubblica",
    },
    print: {
      lead: "metti laiive sulla tua porta. poster, volantini e adesivi con un codice QR a laiive.com, per la tipografia o per la stampante di casa.",
      preview: "i poster del kit",
      download: "scarica il kit",
      also: "anche in",
      contents: "dentro: 9 poster, una domanda ciascuno · 9 poster labbra senza parole · adesivi con QR e con le labbra · volantini A6 · da A3 ad A6 · una cartella per la tipografia con abbondanza e crocini, una per stampare a casa in formato esatto · una nota per la tipografia",
    },
  },
  ca: {
    map: {
      region: "Mapa dels esdeveniments",
      legend: "Gèneres",
      unsupported: "Aquest navegador no pot dibuixar el mapa. La llista continua funcionant.",
      tapPoint: "Toca un punt per veure què hi ha allà.",
      families: { electronic: "Electrònica", hiphop: "Hip-hop i R&B", rock: "Rock i punk", world: "World i llatí", jazz: "Jazz i soul", folk: "Folk i pop", classical: "Clàssica", other: "Altres" },
    },
    chat: {
      placeholder: "cerca el teu esdeveniment aquí…",
      statusReading: "llegint la teva pregunta…",
      statusSearching: "cercant esdeveniments…",
      examples: [
        "concerts aquesta nit a Madrid",
        "concerts aquest cap de setmana a Barcelona",
        "concerts a Milano la setmana que ve",
        "què hi ha a Bergamo?",
        "concerts a Lisboa aquesta setmana",
        "concerts aquest cap de setmana a San Francisco",
      ],
      promoteAsk: "promous música en directe? ets músic?",
      promoteCta: "fes clic aquí",
      statusWriting: "escrivint…",
      rateLimited: "Estàs enviant missatges molt ràpid — espera un minut.",
      rateLimitedAnon: "Aquest és el límit gratuït per ara. [Inicia sessió →](/auth) per a un límit més alt.",
      dailyLimit: "Això és tot per avui. Torna demà.",
      dailyLimitAnon: "S'han acabat les preguntes gratuïtes d'avui. [Inicia sessió →](/auth) per continuar.",
      sessionExpired: "La teva sessió ha caducat. [Torna a iniciar sessió →](/auth)",
      shared: "T'han enviat aquest esdeveniment.",
      genericError: "Alguna cosa ha anat malament.",
      graphUnavailable: "Ara mateix no puc consultar els esdeveniments. Torna-ho a provar d'aquí a uns minuts.",
      questionUnread: "No he pogut llegir la teva pregunta. Torna-ho a provar d'aquí a un moment.",
      replyFailed: "No he pogut acabar la resposta. Els esdeveniments que vegis continuen sent vàlids; torna-ho a provar d'aquí a un moment.",
      stop: "Atura",
      send: "Envia",
      feedbackUp: "Útil",
      feedbackDown: "Poc útil",
      feedbackReasonPlaceholder: "Què ha fallat? (opcional)",
      feedbackThanks: "Gràcies pel feedback",
      showMore: (next) => `mostra ${next} més`,
      manyResults: (total) =>
        `${total} esdeveniments trobats. Afina per gènere, hora d'inici o distància per a una llista més curta.`,
      shareLocation: "fes servir la meva ubicació",
      locationDenied: "El navegador no ha compartit la ubicació. Escriu la teva ciutat o poble.",
      lookFurther: (km) => `Busca fins a ${km} km`,
      followUps: {
        label: "suggeriments",
        tonight: "només aquesta nit",
        tomorrow: "només demà",
        saturday: "només aquest dissabte",
        free: "només els gratuïts",
        others: "ensenya-me'n d'altres",
        anyGenre: "qualsevol gènere",
        nextDays: "en els propers 30 dies",
        genre: (genre) => `només ${genre}`,
      },
      mapView: "mode mapa",
      viewList: "Llista",
      viewMap: "Mapa",
      resultCount: (total) => (total === "1" ? "1 esdeveniment" : `${total} esdeveniments`),
      close: "tanca",
      withoutPlace: (count) =>
        `${count} esdeveniment${count === 1 ? "" : "s"} sense lloc al mapa`,
    },
    auth: {
      signInTitle: "inicia sessió",
      welcomeBack: "hola de nou",
      signUpTitle: "crea un compte",
      displayNamePlaceholder: "nom visible (opcional)",
      emailPlaceholder: "correu",
      passwordPlaceholder: "contrasenya", // pragma: allowlist secret
      signIn: "inicia sessió",
      signUp: "registra't",
      or: "o",
      google: "continua amb google",
      toSignUp: "sense compte? registra't",
      toSignIn: "ja tens compte? inicia sessió",
      withoutAccount: "continua sense compte →",
      checkInbox: "Revisa el correu per confirmar l'adreça i després inicia sessió.",
      finishing: "completant l'inici de sessió…",
      promoterSessionStale: "Ja ets promotor, però aquesta sessió encara és l'anterior — torna a iniciar sessió per obrir pro.",
      failed: "No s'ha pogut iniciar la sessió",
      googleFailed: "No s'ha pogut iniciar la sessió amb Google",
      proInvite: "promotor, músic, propietari d'una sala?",
      proCta: "registra't gratis com a pro i els teus concerts entren directes a laiive i es mostren a primera línia →",
    },
    account: {
      back: "enrere",
      title: "compte",
      you: "tu",
      displayName: "nom visible",
      displayNamePlaceholder: "com et saludem",
      language: "idioma",
      appearance: "aparença",
      appearanceLight: "clar",
      appearanceDark: "fosc",
      appearanceSystem: "sistema",
      save: "desa",
      promoter: "promotor",
      becomePromoter: "publica les teves nits",
      becomePromoterCta: "fes-te promotor",
      becamePromoter: "ja ets promotor — pots publicar",
      profileSaved: "perfil desat",
      saveFailed: "no s'ha pogut desar",
      places: "els teus llocs",
      homePlace: "lloc de casa",
      homePlacePlaceholder: "una ciutat, p. ex. Girona",
      usualPlaces: "llocs habituals",
      usualPlacesPlaceholder: "fins a cinc ciutats, separades per comes",
      interests: "música que t'agrada",
      interestsPlaceholder: "gèneres separats per comes, p. ex. techno, jazz",
    },
    org: {
      back: 'enrere',
      title: 'la teva organització',
      noneTitle: 'digues-nos qui ets',
      noneNote:
        'Una organització és la sala, la banda, la promotora o l’agència per a la qual actues. És propietària del que publiques i decideix qui ho pot editar.',
      kind: 'tipus',
      kindVenue: 'sala',
      kindArtist: 'artista',
      kindPromoter: 'promotor',
      kindAgency: 'management / agència',
      name: 'nom',
      namePlaceholder: 'Sala Apolo',
      relation: 'el teu vincle',
      relationPlaceholder: 'tria…',
      relationOwner: 'propietari/ària',
      relationEmployee: 'empleat/ada',
      relationFreelance: 'freelance',
      relationMember: 'membre',
      evidenceHint: 'La web i els contactes són el que revisem quan verifiquem una reclamació.',
      address: 'adreça',
      eventsAll: (total: number) => `els ${total}`,
      website: 'web',
      phone: 'telèfon',
      contactEmail: 'correu de contacte',
      create: 'crea organització',
      save: 'desa',
      saved: 'organització desada',
      saveFailed: 'no s’ha pogut desar',
      tabs: { org: 'organització', scenes: 'escenaris', artists: 'artistes', events: 'esdeveniments' },
      readOnlyNote: 'només els propietaris i administradors poden canviar-les.',
      claimsNone: 'encara res.',
      eventsNone: 'encara no has publicat res.',
      editEvent: 'edita',
      editCancel: 'cancel·la',
      capacity: (n: number) => `aforament ${n}`,
      venueType: 'tipus de sala',
      capacityField: 'aforament',
      description: 'descripció',
      genres: 'gèneres',
      genresPlaceholder: 'jazz, funk, …',
      entitySaved: 'desat',
      photo: 'foto',
      photoRemove: 'treu la foto',
      photoTooLarge: 'aquesta foto passa de 2 MB',
      pending: 'en revisió',
      verified: 'verificat',
      withdraw: 'deixa de gestionar',
      withdrawn: 'ja no ho gestiones',
      searchVenue: 'afegeix una sala',
      searchArtist: 'afegeix un artista',
      searchNote:
        'Afegir-ho vol dir que parles per ell. Ho comprovem abans que aparegui com a verificat.',
      searchPlaceholder: 'cerca per nom…',
      searchNone: 'res amb aquest nom.',
      claim: 'afegeix',
      claimDone: (name: string) => `afegit: ${name}`,
      claimFailed: 'no s’ha pogut registrar',
      claimConflict: 'ja és teu',
      claimMissing: 'no ho hem trobat',
      rosterTitle: 'qui hi és',
      seatOwner: 'propietari',
      seatAdmin: 'administrador',
      seatMember: 'membre',
      inviteTitle: 'convida un membre',
      inviteWhat: 'què passa quan convides algú',
      inviteNote:
        'Reps un enllaç per enviar-l’hi tu. Funciona un cop, només per a aquella adreça, i dura 14 dies.',
      inviteEmail: 'el seu correu',
      inviteSend: 'crea un enllaç',
      invitePending: 'pendents d’acceptar',
      inviteCopy: 'copia l’enllaç',
      inviteCopied: 'enllaç copiat',
      inviteCopyFailed: 'no s’ha pogut copiar: selecciona l’enllaç i copia’l a mà',
      inviteRevoke: 'cancel·la',
      inviteRevoked: 'invitació cancel·lada',
      inviteRevokeFailed: 'no s’ha pogut cancel·lar',
      inviteReady: (email: string) =>
        `enllaç a punt per a ${email}: copia’l ara, només es mostra un cop`,
      inviteExpires: (date: string) => `caduca el ${date}`,
      inviteFailed: 'no s’ha pogut crear la invitació',
      inviteConflict: 'aquella adreça ja té una invitació pendent',
      legacySearch: 'troba’l',
      askArtist: 'músic/a',
      askPromoter: 'promotor/a',
      askVenue: 'una sala',
      askOther: 'una altra cosa (agència, segell, col·lectiu…)',
      nameAny: 'com es diu?',
      nameArtist: 'la teva banda es diu',
      namePromoter: 'la teva empresa es diu',
      nameVenue: 'la teva sala es diu',
      nameAgency: 'la teva organització es diu',
      cityQuestion: 'on sou?',
      cityPlaceholder: 'Barcelona',
      next: 'continua',
      matchTitle: 'ja és a laiive?',
      orgExists: (name: string) => `«${name}» ja és una organització a laiive`,
      askJoin: 'demana unir-t’hi',
      isThisYou: 'ets tu?',
      thatsMe: 'soc jo',
      runBy: (org: string) => `ja ho porta «${org}»`,
      askJoinThem: 'demana unir-te a ells',
      noneOfThese: 'cap d’aquestes, la meva és nova',
      joinSent: 'sol·licitud enviada',
      joinWaiting: 'La teva sol·licitud per unir-te espera la seva resposta. Seràs dins tan bon punt acceptin.',
      joinOwnInstead: 'crea la teva en lloc d’això',
      joinFailed: 'no s’ha pogut enviar la sol·licitud',
      joinRequestsTitle: 'demanen unir-se',
      joinAccept: 'accepta',
      joinDecline: 'rebutja',
      joinAccepted: 'ja és dins',
      joinDeclined: 'sol·licitud rebutjada',
      joinDecideFailed: 'no s’ha pogut registrar',
      role: 'rol',
      roleSaved: 'rol desat',
      leave: 'surt',
      left: 'has sortit de l’organització',
      remove: 'treu',
      removed: 'seient retirat',
      lastOwnerNote: 'Nomena algú altre propietari abans de sortir.',
      secondOwnerNudge: 'Afegeix un segon propietari perquè l’organització no quedi mai bloquejada.',
    },
    invite: {
      joining: 'entrant',
      welcome: 'ja hi ets',
      alreadyIn: 'ja eres en aquesta organització',
      staleSession: 'Ja hi ets, però aquest navegador necessita un moment. Tanca la sessió i torna a entrar.',
      unknown: 'Aquest enllaç d’invitació no és vàlid. Demana’n un de nou a qui te l’ha enviat.',
      spent: 'Aquesta invitació ja s’ha fet servir.',
      expired: 'Aquesta invitació ha caducat. Demana’n una de nova a qui te l’ha enviat.',
      failed: 'Alguna cosa ha fallat acceptant la invitació.',
      leave: 'ves a laiive',
    },
    pro: {
      publishingAs: "publicant com a",
      needsPro: "Per publicar esdeveniments cal un compte de promotor.",
      signInLink: "inicia sessió →",
      onboardingVideo: "Com es publica a laiive, en quatre passos",
      onboardingDismiss: "no ho tornis a mostrar",
      statusExtracting: "llegint el que has enviat…",
      readingFile: (name) => `llegint ${name}…`,
      listeningTo: (name) => `escoltant ${name} (els primers 90 segons)…`,
      dailyLimit: "No queden més missatges per avui. Torna demà.",
      dailyLimitForm: "Encara pots omplir el formulari i publicar-lo.",
      dailyLimitFiles: "No queden més fitxers per avui. Encara pots escriure les dades.",
      tooSlow: "Ha trigat massa. Torna-ho a provar o envia'n una part més petita.",
      tooLong: "És massa per a un sol missatge. Envia-ho en parts més petites.",
      formReady: "El formulari està al dia. Revisa els camps marcats i publica'l.",
      notPromoter: "El teu compte encara no és de promotor.",
      genericError: "Alguna cosa ha anat malament",
      couldNotRead: "No s'ha pogut llegir aquest fitxer",
      published: (name) => `Publicat — ${name} ja és a laiive`,
      publishedMarker: (name, k, n) => `He publicat "${name}" (esdeveniment ${k} de ${n}).`,
      walkComplete: (n) =>
        n > 1
          ? `Els ${n} esdeveniments ja són a laiive. Envia un altre llistat quan vulguis.`
          : `El teu esdeveniment ja és a laiive. Envia un altre llistat quan vulguis.`,
      alreadyExists: "Aquest esdeveniment ja és a laiive.",
      alreadyYours: "Ja has publicat aquest esdeveniment. Per canviar-lo, ves a [la teva organització](/pro/org).",
      nextEvent: "passa al proper esdeveniment",
      closeForm: "tanca aquest formulari",
      skippedMarker: (name, k, n) => `"${name}" ja era a laiive i l'he saltat (esdeveniment ${k} de ${n}).`,
      publishFailed: "No s'ha pogut publicar",
      eventOf: (k, n) => `esdeveniment ${k} de ${n}`,
      attach: "Adjunta un cartell, document o gravació",
      send: "Envia",
      placeholder: "artista, sala, data, preu…",
    },
    form: {
      title: "detalls de l'esdeveniment",
      stillNeeded: (n) => (n === 1 ? "en falta 1" : `en falten ${n}`),
      labels: {
        name: "nom de l'esdeveniment",
        artists: "artistes",
        start_at: "comença",
        venue: "sala",
        address: "adreça",
        city: "ciutat",
        price_min: "preu des de",
        price_max: "preu fins a",
        price_currency: "moneda",
        genre: "gènere",
        ticket_url: "enllaç d'entrades",
        description: "descripció",
      },
      missingPlaceholder: "l'assistent no ho ha pogut trobar",
      hour: "hora",
      correctedTitle: "corregit — canvia el que no quadri",
      checkThis: "revisa això",
      ticketNoteAria: "sobre l'enllaç d'entrades",
      ticketNote:
        "laiive encara no ven entrades — aquest enllaç porta directament on ja les vens. La venda aquí arribarà.",
      ticketInvalid: "això no sembla una adreça web",
      publish: "publica a laiive",
      publishing: "publicant…",
      editTitle: "edita l'esdeveniment",
      saveChanges: "desa els canvis",
      savingChanges: "desant…",
      fillHint: (fields) => `omple ${fields} — escrivint aquí o dient-ho a l'assistent`,
      addArtist: "+ afegir artista",
      removeArtist: "treure artista",
      artistPlaceholder: "nom de l'artista o del grup",
      addressOnFile: "registrada a laiive",
      venueSuggestionsAria: "sales que laiive ja coneix",
      groupLabel: "part d'un festival o cicle",
      groupPlaceholder: "buit si és una nit sola",
      groupKind: "tipus",
      groupKinds: { festival: "festival", town_celebration: "festa major", convention: "convenció", distributed_festival: "festival en diverses ciutats", season: "temporada o cicle", other: "altre" },
    },
    cards: {
      free: "gratuït",
      readMore: "+ llegeix més",
      less: "− menys",
      openMaps: "com arribar-hi a Google Maps",
      noDirections: "no hem trobat com arribar-hi",
      source: "font",
      save: "desa",
      saved: "desat",
      webAria: "D'on surt això?",
      verifiedAria: "Qui ho ha confirmat?",
      verifiedTitle:
        "Confirmat per un promotor d'aquest esdeveniment, des del seu compte: l'hora, el preu i la porta són els que va indicar.",
      webTitle: "ATENCIÓ: aquest esdeveniment no està verificat, ve d'una cerca a internet. La data i l'hora poden estar malament.",
      webVerifiedNote: "Els esdeveniments publicats des d'un compte LAIIVE PRO es mostren primer i com a verificats.",
      timeUnknown: "hora per confirmar",
      formats: { "dj-set": "DJ set", festival: "festival", party: "festa", workshop: "taller", tribute: "tribut", "jam-session": "jam session", "open-mic": "micro obert", brunch: "brunch", theatre: "teatre" },
      share: "comparteix",
      priceNa: "n/d",
      tbc: "p.c.",
      genre: "gènere",
      lineup: "cartell",
      about: "sobre",
      directions: "Com arribar",
      tickets: "Entrades",
      noTickets: "enllaç no disponible",
      alsoNearby: (weekday) => `també ${weekday} a prop`,
      shareInstagram: "copia i obre Instagram",
      shareMore: "més maneres de compartir",
      shareCopy: "copia",
      shareCopied: "enllaç copiat",
      sharePaste: "Copiat: enganxa-ho al xat o a la publicació.",
      shareCopyFailed: "no s’ha pogut copiar: selecciona l’enllaç i copia’l a mà",
    },
    savedPage: {
      title: "desats",
      empty: "Encara no has desat res.",
      emptyHint: "Desa una targeta i t'espera aquí.",
      upcoming: "properament",
      past: "ja han passat",
      failed: "no s'han pogut carregar els desats",
      retry: "torna-ho a provar",
      back: "enrere",
    },
    menu: {
      privacy: "privacitat",
      signOut: "tanca la sessió",
      signIn: "inicia sessió",
      settings: "configuració",
      pro: "laiive pro",
      toLaiive: "torna a laiive",
      saved: "desats",
      print: "kit d'impressió",
      aria: "Menú del compte",
    },
    voice: {
      speak: "Parla en lloc d'escriure",
      stop: "Atura i transcriu",
      denied: "Sense permís de micròfon",
      nothing: "No ha arribat res — digues-ho una altra vegada",
      failed: "No s'ha pogut transcriure",
      dailyLimit: "No queden més gravacions per avui. Encara pots escriure.",
      dailyLimitAnon: "S'han acabat les gravacions gratuïtes d'avui. Inicia sessió per continuar, o escriu.",
    },
    notFound: {
      back: "torna al xat →",
    },
    promote: {
      title: "publica un esdeveniment en 3 fases",
      step1: "puja el teu esdeveniment",
      photo: "una foto del teu cartell",
      audio: "una nota de veu",
      text: "un text escrit",
      step2: "completa el formulari i revisa'l",
      step3: "prem publicar",
    },
    print: {
      lead: "posa laiive a la teva porta. pòsters, flyers i adhesius amb un codi QR a laiive.com, per a la impremta o per a la impressora de casa.",
      preview: "els pòsters del kit",
      download: "descarrega el kit",
      also: "també en",
      contents: "a dins: 9 pòsters, una pregunta cadascun · 9 pòsters de llavis sense paraules · adhesius amb QR i de llavis · flyers A6 · d'A3 a A6 · una carpeta per a la impremta amb sang i marques de tall, una altra per imprimir a casa a mida exacta · una nota per a la impremta",
    },
  },
  fr: {
    map: {
      region: "Carte des événements",
      legend: "Genres",
      unsupported: "Ce navigateur ne peut pas afficher la carte. La liste fonctionne toujours.",
      tapPoint: "Touche un point pour voir ce qui s'y passe.",
      families: { electronic: "Électro", hiphop: "Hip-hop & R&B", rock: "Rock & punk", world: "World & latino", jazz: "Jazz & soul", folk: "Folk & pop", classical: "Classique", other: "Autres" },
    },
    chat: {
      placeholder: "cherche ton événement ici…",
      statusReading: "je lis ta question…",
      statusSearching: "je cherche des événements…",
      examples: [
        "concerts ce soir à Madrid",
        "concerts ce week-end à Barcelona",
        "concerts à Milano la semaine prochaine",
        "que faire à Bergamo ?",
        "concerts à Lisboa cette semaine",
        "concerts ce week-end à San Francisco",
      ],
      promoteAsk: "tu organises des concerts ? tu es musicien ?",
      promoteCta: "clique ici",
      statusWriting: "j'écris…",
      rateLimited: "Tu envoies des messages un peu vite — attends une minute.",
      rateLimitedAnon: "C'est la limite gratuite pour l'instant. [Connecte-toi →](/auth) pour une limite plus haute.",
      dailyLimit: "C'est tout pour aujourd'hui. Reviens demain.",
      dailyLimitAnon: "Les questions gratuites du jour sont épuisées. [Connecte-toi →](/auth) pour continuer.",
      sessionExpired: "Ta session a expiré. [Reconnecte-toi →](/auth)",
      shared: "Quelqu'un t'a envoyé cette soirée.",
      genericError: "Quelque chose s'est mal passé.",
      graphUnavailable: "Je n'arrive pas à consulter les événements pour le moment. Réessaie dans quelques minutes.",
      questionUnread: "Je n'ai pas pu lire ta question. Réessaie dans un instant.",
      replyFailed: "Je n'ai pas pu finir ma réponse. Les événements affichés restent valables ; réessaie dans un instant.",
      stop: "Arrêter",
      send: "Envoyer",
      feedbackUp: "Utile",
      feedbackDown: "Pas utile",
      feedbackReasonPlaceholder: "Qu'est-ce qui n'a pas marché ? (facultatif)",
      feedbackThanks: "Merci pour ton retour",
      showMore: (next) => `afficher ${next} de plus`,
      manyResults: (total) =>
        `${total} événements trouvés. Précise le genre, l'heure de début ou la distance pour une liste plus courte.`,
      shareLocation: "utiliser ma position",
      locationDenied: "Le navigateur n'a pas partagé ta position. Écris ta ville ou ton village.",
      lookFurther: (km) => `Chercher jusqu'à ${km} km`,
      followUps: {
        label: "suggestions",
        tonight: "seulement ce soir",
        tomorrow: "seulement demain",
        saturday: "seulement ce samedi",
        free: "seulement les gratuits",
        others: "montre-m'en d'autres",
        anyGenre: "n'importe quel genre",
        nextDays: "dans les 30 prochains jours",
        genre: (genre) => `seulement ${genre}`,
      },
      mapView: "mode carte",
      viewList: "Liste",
      viewMap: "Carte",
      resultCount: (total) => (total === "1" ? "1 événement" : `${total} événements`),
      close: "fermer",
      withoutPlace: (count) =>
        `${count} événement${count === 1 ? "" : "s"} sans lieu sur la carte`,
    },
    auth: {
      signInTitle: "connexion",
      welcomeBack: "bon retour",
      signUpTitle: "créer un compte",
      displayNamePlaceholder: "nom affiché (facultatif)",
      emailPlaceholder: "e-mail",
      passwordPlaceholder: "mot de passe", // pragma: allowlist secret
      signIn: "se connecter",
      signUp: "s'inscrire",
      or: "ou",
      google: "continuer avec google",
      toSignUp: "pas de compte ? inscris-toi",
      toSignIn: "déjà un compte ? connecte-toi",
      withoutAccount: "continuer sans compte →",
      checkInbox: "Vérifie ta boîte mail pour confirmer ton adresse, puis connecte-toi.",
      finishing: "connexion en cours…",
      promoterSessionStale: "Tu es promoteur, mais cette session est encore l'ancienne — reconnecte-toi pour ouvrir pro.",
      failed: "Connexion impossible",
      googleFailed: "Connexion avec Google impossible",
      proInvite: "promoteur, musicien, propriétaire d'une salle ?",
      proCta: "inscris-toi gratuitement en pro : tes concerts arrivent directement sur laiive et s'affichent en première ligne →",
    },
    account: {
      back: "retour",
      title: "compte",
      you: "toi",
      displayName: "nom affiché",
      displayNamePlaceholder: "comment on te salue",
      language: "langue",
      appearance: "apparence",
      appearanceLight: "clair",
      appearanceDark: "sombre",
      appearanceSystem: "système",
      save: "enregistrer",
      promoter: "promoteur",
      becomePromoter: "publie tes soirées",
      becomePromoterCta: "devenir promoteur",
      becamePromoter: "tu es promoteur — tu peux publier",
      profileSaved: "profil enregistré",
      saveFailed: "enregistrement impossible",
      places: "tes lieux",
      homePlace: "lieu de vie",
      homePlacePlaceholder: "une ville, p. ex. Marseille",
      usualPlaces: "lieux habituels",
      usualPlacesPlaceholder: "jusqu'à cinq villes, séparées par des virgules",
      interests: "musique que tu aimes",
      interestsPlaceholder: "genres séparés par des virgules, p. ex. techno, jazz",
    },
    org: {
      back: 'retour',
      title: 'ton organisation',
      noneTitle: 'dis-nous qui tu es',
      noneNote:
        'Une organisation, c’est la salle, le groupe, le promoteur ou l’agence pour qui tu agis. Elle possède ce que tu publies et décide qui peut le modifier.',
      kind: 'type',
      kindVenue: 'salle',
      kindArtist: 'artiste',
      kindPromoter: 'promoteur',
      kindAgency: 'management / agence',
      name: 'nom',
      namePlaceholder: 'Le Molotov',
      relation: 'ton lien',
      relationPlaceholder: 'choisis…',
      relationOwner: 'propriétaire',
      relationEmployee: 'salarié·e',
      relationFreelance: 'freelance',
      relationMember: 'membre',
      evidenceHint: 'Le site web et les contacts sont ce que nous vérifions quand nous examinons une demande.',
      address: 'adresse',
      eventsAll: (total: number) => `les ${total}`,
      website: 'site web',
      phone: 'téléphone',
      contactEmail: 'e-mail de contact',
      create: 'créer l’organisation',
      save: 'enregistrer',
      saved: 'organisation enregistrée',
      saveFailed: 'enregistrement impossible',
      tabs: { org: 'organisation', scenes: 'scènes', artists: 'artistes', events: 'événements' },
      readOnlyNote: 'seuls les propriétaires et les administrateurs peuvent les modifier.',
      claimsNone: 'rien pour l’instant.',
      eventsNone: 'tu n’as encore rien publié.',
      editEvent: 'modifier',
      editCancel: 'annuler',
      capacity: (n: number) => `capacité ${n}`,
      venueType: 'type de salle',
      capacityField: 'capacité',
      description: 'description',
      genres: 'genres',
      genresPlaceholder: 'jazz, funk, …',
      entitySaved: 'enregistré',
      photo: 'photo',
      photoRemove: 'retirer la photo',
      photoTooLarge: 'cette photo dépasse 2 Mo',
      pending: 'en cours de vérification',
      verified: 'vérifié',
      withdraw: 'ne plus gérer',
      withdrawn: 'tu ne le gères plus',
      searchVenue: 'ajouter une salle',
      searchArtist: 'ajouter un artiste',
      searchNote:
        'L’ajouter, c’est parler en son nom. Nous vérifions avant qu’il apparaisse comme vérifié.',
      searchPlaceholder: 'chercher par nom…',
      searchNone: 'rien à ce nom.',
      claim: 'ajouter',
      claimDone: (name: string) => `${name} ajouté`,
      claimFailed: 'enregistrement impossible',
      claimConflict: 'c’est déjà à toi',
      claimMissing: 'introuvable',
      rosterTitle: 'qui en fait partie',
      seatOwner: 'propriétaire',
      seatAdmin: 'administrateur',
      seatMember: 'membre',
      inviteTitle: 'inviter un membre',
      inviteWhat: 'ce qui se passe quand tu invites quelqu’un',
      inviteNote:
        'Tu reçois un lien à lui envoyer toi-même. Il marche une seule fois, seulement pour cette adresse, et dure 14 jours.',
      inviteEmail: 'son e-mail',
      inviteSend: 'créer un lien',
      invitePending: 'en attente d’acceptation',
      inviteCopy: 'copier le lien',
      inviteCopied: 'lien copié',
      inviteCopyFailed: 'copie impossible : sélectionne le lien et copie-le à la main',
      inviteRevoke: 'annuler',
      inviteRevoked: 'invitation annulée',
      inviteRevokeFailed: 'annulation impossible',
      inviteReady: (email: string) =>
        `lien prêt pour ${email} : copie-le maintenant, il ne s’affiche qu’une fois`,
      inviteExpires: (date: string) => `expire le ${date}`,
      inviteFailed: 'impossible de créer l’invitation',
      inviteConflict: 'cette adresse a déjà une invitation en attente',
      legacySearch: 'le trouver',
      askArtist: 'musicien·ne',
      askPromoter: 'promoteur·rice',
      askVenue: 'une salle',
      askOther: 'autre (agence, label, collectif…)',
      nameAny: 'comment ça s’appelle ?',
      nameArtist: 'ton groupe s’appelle',
      namePromoter: 'ta société s’appelle',
      nameVenue: 'ta salle s’appelle',
      nameAgency: 'ton organisation s’appelle',
      cityQuestion: 'où êtes-vous ?',
      cityPlaceholder: 'Marseille',
      next: 'continuer',
      matchTitle: 'déjà sur laiive ?',
      orgExists: (name: string) => `« ${name} » est déjà une organisation sur laiive`,
      askJoin: 'demander à la rejoindre',
      isThisYou: 'c’est toi ?',
      thatsMe: 'c’est moi',
      runBy: (org: string) => `déjà géré par « ${org} »`,
      askJoinThem: 'demander à les rejoindre',
      noneOfThese: 'aucune de celles-ci, la mienne est nouvelle',
      joinSent: 'demande envoyée',
      joinWaiting: 'Ta demande attend leur réponse. Tu seras dedans dès qu’ils acceptent.',
      joinOwnInstead: 'créer la mienne à la place',
      joinFailed: 'impossible d’envoyer la demande',
      joinRequestsTitle: 'demandent à rejoindre',
      joinAccept: 'accepter',
      joinDecline: 'refuser',
      joinAccepted: 'c’est fait, la personne est dedans',
      joinDeclined: 'demande refusée',
      joinDecideFailed: 'enregistrement impossible',
      role: 'rôle',
      roleSaved: 'rôle enregistré',
      leave: 'quitter',
      left: 'tu as quitté l’organisation',
      remove: 'retirer',
      removed: 'siège retiré',
      lastOwnerNote: 'Nomme quelqu’un d’autre propriétaire avant de partir.',
      secondOwnerNudge: 'Ajoute un second propriétaire pour que l’organisation ne soit jamais bloquée.',
    },
    invite: {
      joining: 'connexion à l’organisation',
      welcome: 'tu en fais partie',
      alreadyIn: 'tu faisais déjà partie de cette organisation',
      staleSession: 'Tu en fais partie, mais ce navigateur a besoin d’un moment. Déconnecte-toi puis reconnecte-toi.',
      unknown: 'Ce lien d’invitation n’est pas valide. Demandes-en un nouveau à la personne qui te l’a envoyé.',
      spent: 'Cette invitation a déjà été utilisée.',
      expired: 'Cette invitation a expiré. Demandes-en une nouvelle à la personne qui te l’a envoyée.',
      failed: 'Quelque chose a échoué en acceptant l’invitation.',
      leave: 'aller sur laiive',
    },
    pro: {
      publishingAs: "publication en tant que",
      needsPro: "Pour publier des événements, il faut un compte promoteur.",
      signInLink: "se connecter →",
      onboardingVideo: "Comment publier sur laiive, en quatre étapes",
      onboardingDismiss: "ne plus afficher",
      statusExtracting: "je lis ce que tu as envoyé…",
      readingFile: (name) => `lecture de ${name}…`,
      listeningTo: (name) => `j'écoute ${name} (les 90 premières secondes)…`,
      dailyLimit: "Plus de messages pour aujourd'hui. Reviens demain.",
      dailyLimitForm: "Tu peux encore remplir le formulaire et le publier.",
      dailyLimitFiles: "Plus de fichiers pour aujourd'hui. Tu peux encore écrire les détails.",
      tooSlow: "Ça a pris trop de temps. Réessaie, ou envoie une partie plus petite.",
      tooLong: "C'est trop pour un seul message. Envoie-le en plusieurs parties.",
      formReady: "Le formulaire est à jour. Vérifie les champs marqués, puis publie-le.",
      notPromoter: "Ton compte n'est pas encore un compte promoteur.",
      genericError: "Quelque chose s'est mal passé",
      couldNotRead: "Impossible de lire ce fichier",
      published: (name) => `Publié — ${name} est sur laiive`,
      publishedMarker: (name, k, n) => `J'ai publié "${name}" (événement ${k} sur ${n}).`,
      walkComplete: (n) =>
        n > 1
          ? `Les ${n} événements sont sur laiive. Envoie une autre liste quand tu veux.`
          : `Ton événement est sur laiive. Envoie une autre liste quand tu veux.`,
      alreadyExists: "Cet événement est déjà sur laiive.",
      alreadyYours: "Tu as déjà publié cet événement. Pour le modifier, va sur [ton organisation](/pro/org).",
      nextEvent: "passer à l'événement suivant",
      closeForm: "fermer ce formulaire",
      skippedMarker: (name, k, n) => `"${name}" était déjà sur laiive, je l'ai passé (événement ${k} sur ${n}).`,
      publishFailed: "Publication impossible",
      eventOf: (k, n) => `événement ${k} sur ${n}`,
      attach: "Joins une affiche, un document ou un enregistrement",
      send: "Envoyer",
      placeholder: "artiste, salle, date, prix…",
    },
    form: {
      title: "détails de l'événement",
      stillNeeded: (n) => (n === 1 ? "il en manque 1" : `il en manque ${n}`),
      labels: {
        name: "nom de l'événement",
        artists: "artistes",
        start_at: "début",
        venue: "salle",
        address: "adresse",
        city: "ville",
        price_min: "prix à partir de",
        price_max: "prix jusqu'à",
        price_currency: "devise",
        genre: "genre",
        ticket_url: "lien billetterie",
        description: "description",
      },
      missingPlaceholder: "l'assistant ne l'a pas trouvé",
      hour: "heure",
      correctedTitle: "corrigé — change ce qui ne va pas",
      checkThis: "vérifie ceci",
      ticketNoteAria: "à propos du lien billetterie",
      ticketNote:
        "laiive ne vend pas encore de billets — ce lien mène directement là où tu les vends déjà. La vente ici arrivera.",
      ticketInvalid: "ça ne ressemble pas à une adresse web",
      publish: "publier sur laiive",
      publishing: "publication…",
      editTitle: "modifier l'événement",
      saveChanges: "enregistrer les modifications",
      savingChanges: "enregistrement…",
      fillHint: (fields) => `complète ${fields} — en écrivant ici ou en le disant à l'assistant`,
      addArtist: "+ ajouter un artiste",
      removeArtist: "retirer l'artiste",
      artistPlaceholder: "nom de l'artiste ou du groupe",
      addressOnFile: "enregistrée sur laiive",
      venueSuggestionsAria: "salles que laiive connaît déjà",
      groupLabel: "partie d'un festival ou d'un cycle",
      groupPlaceholder: "vide pour une soirée unique",
      groupKind: "type",
      groupKinds: { festival: "festival", town_celebration: "fête locale", convention: "convention", distributed_festival: "festival dans plusieurs villes", season: "saison ou cycle", other: "autre" },
    },
    cards: {
      free: "gratuit",
      readMore: "+ lire la suite",
      less: "− moins",
      openMaps: "itinéraire sur Google Maps",
      noDirections: "itinéraire introuvable",
      source: "source",
      save: "enregistrer",
      saved: "enregistré",
      webAria: "D'où ça vient ?",
      verifiedAria: "Qui l'a confirmé ?",
      verifiedTitle:
        "Confirmé par un promoteur de cet événement, depuis son compte : l'heure, le prix et l'entrée sont ceux qu'il a indiqués.",
      webTitle: "ATTENTION : cet événement n'est pas vérifié, il vient d'une recherche sur internet. La date et l'heure peuvent être fausses.",
      webVerifiedNote: "Les événements publiés depuis un compte LAIIVE PRO apparaissent en premier et comme vérifiés.",
      timeUnknown: "heure à confirmer",
      formats: { "dj-set": "DJ set", festival: "festival", party: "soirée", workshop: "atelier", tribute: "hommage", "jam-session": "jam session", "open-mic": "scène ouverte", brunch: "brunch", theatre: "théâtre" },
      share: "partager",
      priceNa: "n/c",
      tbc: "à conf.",
      genre: "genre",
      lineup: "line-up",
      about: "à propos",
      directions: "Itinéraire",
      tickets: "Billets",
      noTickets: "lien non disponible",
      alsoNearby: (weekday) => `aussi ${weekday} à côté`,
      shareInstagram: "copier et ouvrir Instagram",
      shareMore: "plus de façons de partager",
      shareCopy: "copier",
      shareCopied: "lien copié",
      sharePaste: "Copié : colle-le dans le chat ou dans ta publication.",
      shareCopyFailed: "copie impossible : sélectionne le lien et copie-le à la main",
    },
    savedPage: {
      title: "enregistrés",
      empty: "Tu n'as encore rien enregistré.",
      emptyHint: "Enregistre une carte et elle t'attend ici.",
      upcoming: "à venir",
      past: "déjà passés",
      failed: "impossible de charger tes enregistrements",
      retry: "réessayer",
      back: "retour",
    },
    menu: {
      privacy: "confidentialité",
      signOut: "se déconnecter",
      signIn: "se connecter",
      settings: "réglages",
      pro: "laiive pro",
      toLaiive: "retour à laiive",
      saved: "enregistrés",
      print: "kit d'impression",
      aria: "Menu du compte",
    },
    voice: {
      speak: "Parler au lieu d'écrire",
      stop: "Arrêter et transcrire",
      denied: "Pas d'accès au micro",
      nothing: "Rien n'est arrivé — redis-le",
      failed: "Transcription impossible",
      dailyLimit: "Plus d'enregistrements pour aujourd'hui. Tu peux encore écrire.",
      dailyLimitAnon: "Les enregistrements gratuits du jour sont épuisés. Connecte-toi pour continuer, ou écris.",
    },
    notFound: {
      back: "retour au chat →",
    },
    promote: {
      title: "publie un événement en 3 étapes",
      step1: "envoie ton événement",
      photo: "une photo de ton affiche",
      audio: "un message vocal",
      text: "un texte écrit",
      step2: "complète le formulaire et vérifie-le",
      step3: "appuie sur publier",
    },
    print: {
      lead: "mets laiive sur ta porte. des affiches, des flyers et des stickers avec un QR code vers laiive.com, pour l'imprimeur ou ton imprimante.",
      preview: "les affiches du kit",
      download: "télécharger le kit",
      also: "aussi en",
      contents: "dedans : 9 affiches, une question chacune · 9 affiches lèvres sans mots · stickers avec QR et stickers lèvres · flyers A6 · de l'A3 à l'A6 · un dossier pour l'imprimeur avec fond perdu et traits de coupe, un autre pour imprimer chez soi au format exact · une note pour l'imprimeur",
    },
  },
};
