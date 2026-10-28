/**
 * Admin copy — English only, deliberately outside `i18n/translations.ts`.
 *
 * Every other surface in this app is translated into en/es/it/ca, and a
 * missing key there is a compile error rather than a fallback. That rule is
 * right for anything a user sees. This surface has exactly one reader, who
 * speaks English, and putting ~50 keys through four language blocks would add
 * real work to every label forever in exchange for nothing.
 *
 * If a second admin ever arrives who does not read English, move this module
 * into `Translations` rather than bolting a second mechanism beside it.
 */
export const A = {
  title: "Admin",
  nav: { queue: "Review queue", back: "Back to laiive" },

  console: {
    tabs: { usage: "Usage", problems: "Problems", homework: "Homework", mail: "Mail" },
    loading: "Counting…",
    failed: "Could not load this tab.",
    retry: "Try again",
    adminLeftOut: "Your own admin turns are left out of every count.",
    usage: {
      graph: "Graph",
      demand: "Demand vs supply, by city",
      missed: "Missed asks",
      users: "Users",
      interactions: "Interactions",
      searchesByUser: "Searches by user",
      timeSpent: "Time spent",
      returning: "Returning users",
      funnel: "Funnel",
      pros: "Pro users and publishing",
      costs: "Costs",
      graphDown: "Graph unreachable (Aura paused?). The other numbers are fine.",
      demandNote:
        "Asks: chat turns that named the city, or shared a location in it. Upcoming: events in the graph from today on.",
      missedNote:
        "What people asked for when the answer found nothing. Only turns since this console shipped carry it.",
      signedInOnly: "Signed-in users only: anonymous turns carry no session.",
      sessionNote: "A session ends after 30 minutes without a message. Minutes run from the first message to the last.",
      returningNote: "Of the signed-in users active in a week, how many came back the next week. The last week is still running.",
      costsWaiting: "No model costs yet. They arrive when you run make traces on your laptop.",
      costsUpdated: (when: string) => `Model costs as of ${when}, from Phoenix via make traces.`,
      budget: "Budget: $30-50 a month all-in.",
    },
    problems: {
      urgent: "Urgent",
      important: "Important",
      allClear: "Nothing urgent or important right now.",
      health: "Service health",
      downs: "Thumbs down",
      errors: "Pipeline errors",
      http: "Failed requests",
      empty: "Empty answers",
      slow: "Slow answers",
      publishes: "Failed publishes",
      sweeps: "Failed sweeps",
      logs: "Logs",
      logsNote: "Fly keeps the raw logs; nothing copies them here.",
      label: "Label it",
    },
    homework: {
      toLabel: "turns to label",
      labeledWeek: "labeled this week",
      sweepsWaiting: "sweeps waiting",
      sweepsLink: "Review sweeps (local gateway only)",
      empty: "Nothing to label. Every thumbs-down and failed turn has a verdict.",
      verdict: "Was the answer right?",
      right: "Right",
      wrong: "Wrong",
      failureMode: "What went wrong",
      dataset: "Make it a test case in",
      expected: "What should it have said?",
      note: "Note",
      save: "Save and next",
      skip: "Skip",
      saving: "Saving…",
      saved: "Saved.",
      queue: "Next in the queue",
      reason: "Their reason",
      answer: "The answer",
      asked: "What it understood",
      none: "none",
    },
    mail: {
      open: "Open webmail",
      later:
        "Later: a summary of new email, and the chat complaints worth your attention (pro chat first). Not built yet.",
    },
  },

  queue: {
    heading: "Reports",
    waiting: "Waiting",
    all: "All",
    empty: "Nothing waiting. Every sweep has been reviewed.",
    emptyAll: "No reports yet. A sweep writes one when it finishes.",
    loading: "Reading the queue…",
    failed: "Could not read the queue.",
    retry: "Try again",
    backfillKind: "backfill",
  },

  report: {
    back: "All reports",
    selected: (n: number) => `${n} selected`,
    selectAll: "Select all new",
    clear: "Clear",
    approve: "Approve selected",
    approving: "Writing to the graph…",
    dismiss: "Dismiss report",
    dismissing: "Dismissing…",
    dismissPrompt: "Why is this being dismissed? (optional)",
    empty: "This sweep found nothing.",
    loading: "Opening the report…",
    failed: "Could not open the report.",

    colName: "Event",
    colVenue: "Venue",
    colWhen: "Starts",
    colSource: "Source",
    colVerdict: "Verdict",

    // The writer refuses a draft without a venue, so saying so up front beats
    // an "invalid" row in the result afterwards.
    willBeRefused: "will be refused — no venue",
  },

  verdict: {
    new: "new",
    exists: "already in graph",
    similar: "looks similar",
  },

  result: {
    heading: "What was written",
    created: "written",
    duplicate: "already there",
    invalid: "refused",
    error: "failed",
    summary: (created: number, total: number) =>
      `${created} of ${total} written to the graph`,
  },

  stats: {
    failed: "The numbers did not load — the queue below still works.",
    schedulerDown:
      "Schedules are registered but nothing is polling — the next run will not fire until flows/serve.py is up.",
    schedulerUnconfigured: "scheduler not configured (PREFECT_API_URL unset)",
    prefectUnreachable:
      "Prefect Cloud is unreachable — the scheduler may be fine, but this panel cannot see it right now.",
    eventsDaily: "events added · last 30 days",
    waitingReports: "waiting reports",
    waitingCandidates: (n: number) => `${n} candidates to review`,
    creditsMonth: "tavily this month",
    projected: (n: number) => `projected ${n} by month end`,
    graphEvents: "events in the graph",
    graphUnreachable: "graph unreachable (Aura paused?)",
    artistsVenues: (artists: number, venues: number) =>
      `${artists} artists · ${venues} venues`,
    quality: "start time known",
    priceKnown: (pct: number) => `price known ${pct}%`,
    creditsWeekly: "credits per week",
    perSweep: "new candidates per sweep",
    noSweeps: "No sweeps in the window yet.",
    sources: "top sources by new candidates",
    queriesStanding: (standing: number, trial: number) =>
      `${standing} standing · ${trial} trial phrasings`,
    upcoming: "scheduled rounds",
    noDeployments: "No deployments registered in Prefect Cloud.",
    neverRan: "never ran",
  },

  status: {
    dry_run: "waiting",
    approved: "approved",
    dismissed: "dismissed",
    running: "running",
    failed: "failed",
    done: "done",
  } as Record<string, string>,
};
