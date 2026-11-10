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
    tabs: {
      usage: "Usage",
      ai: "AI",
      experiments: "Experiments",
      product: "Product",
      problems: "Problems",
      homework: "Homework",
      mail: "Mail",
    },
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
    ai: {
      improve: "What to improve",
      improveNone: "Nothing stands out in this window.",
      improveNote: "Fixed rules over the numbers below. Each line gives the number and where the fix belongs.",
      retriever: "Retriever",
      publisher: "Publisher",
      reliability: "Reliability and efficiency",
      evals: "Evaluation runs",
      versions: "Versions compared",
      labels: "Your labels on live turns",
      unavailable: "Not measured yet",
      unavailableNote: "Shown as — above. Why each is missing, and what would measure it:",
      proxyNote:
        "Live rates come from real turns and are proxies: a search that found events may still have found the wrong ones. Accuracy comes only from the labeled eval cases (make evals) and your labels in Homework.",
      noRuns: "No eval run stored yet. Run make evals: it now records one row per suite.",
      evalsNote:
        "Pass rate over the labeled cases of the latest run. A known gap counts as a miss: the model disagrees with the label.",
      versionsNote: "Every stored run per suite, newest first, with the prompt, model and commit it ran.",
      labelsNote: "Turns you judged in Homework (latest verdict per turn, skips left out).",
      costNote: "Model cost from Phoenix (make traces), over searches that found events plus publications.",
      unavailableList: [
        {
          metric: "Entity extraction precision / recall / F1",
          why: "the classifier cases pass or fail as a whole; no per-field result is stored",
          unlock: "phase 2: per-field outcomes",
        },
        {
          metric: "Live query plans and template use",
          why: "a turn does not record which plan answered it",
          unlock: "phase 2: eval_records.turn",
        },
        {
          metric: "Multimodal extraction F1",
          why: "no labeled set of flyers, voice notes and documents exists",
          unlock: "phase 3: ~20 labeled submissions",
        },
        {
          metric: "Field-level accuracy, human correction rate, first-pass acceptance",
          why: "the extracted draft is not kept, only the published one",
          unlock: "phase 2: push_turn_records",
        },
        {
          metric: "Entity resolution F1 (publishing)",
          why: "no labeled venue and artist matches for the writer",
          unlock: "phase 3, with the dedup verdicts",
        },
        {
          metric: "Deduplication precision / recall / F1",
          why: "the 52 dedup cases have no verdicts yet",
          unlock: "phase 3: your verdicts (dedup.md)",
        },
        {
          metric: "Retry rate",
          why: "the OpenAI and Neo4j clients retry silently",
          unlock: "phase 2: the classifier's own retries",
        },
        {
          metric: "Human review time",
          why: "the Homework form does not time itself",
          unlock: "phase 2: eval_labels.seconds_spent",
        },
      ],
    },
    product: {
      improve: "What to improve",
      improveNone: "Nothing stands out in this window.",
      growth: "Growth and retention",
      discovery: "Event discovery and engagement",
      ux: "Conversational experience and speed",
      supply: "Publishers and supply",
      unavailable: "Not measured yet",
      unavailableNote: "Shown as — above. Why each is missing, and what would measure it:",
      signedInNote:
        "People are signed-in users: an anonymous visitor carries no id yet, so anonymous turns are counted as turns, not people.",
      cohortsNote:
        "By sign-up week: of the users whose first 1, 7 or 30 days are over, how many chatted again within them. A cohort still inside the period reads —.",
      sessionsNote:
        "Signed-in conversations, cut at 30 minutes of silence. Abandoned: it ended on a search that found nothing or failed. Asked again: a search after an empty one.",
      kindsNote: "What the first sub-query named, in this order: near me, artist, venue, event, genre, city.",
      latencyNote: "The whole answer as the gateway timed it, from the request to the last frame.",
      supplyNote: "Upcoming events in the graph by city, and by the colour family of their first genre.",
      demandLink: "Demand against supply, city by city, is in Usage.",
      unavailableList: [
        {
          metric: "Anonymous DAU / WAU / MAU, retention and abandonment",
          why: "an anonymous visitor carries no id",
          unlock: "phase 2: the session id",
        },
        {
          metric: "Event detail views, outbound clicks (tickets, source, directions), shares",
          why: "the browser reports nothing",
          unlock: "phase 2: ui_events",
        },
        {
          metric: "Map and list use",
          why: "the view switch is kept in the browser only",
          unlock: "phase 2: ui_events",
        },
        {
          metric: "Time to first token, time to first useful result",
          why: "nothing times the stream's first frame",
          unlock: "phase 2: ui_events",
        },
        {
          metric: "Tokens per second",
          why: "the composer's token count is not read",
          unlock: "phase 2: eval_records.turn",
        },
        {
          metric: "Frontend errors",
          why: "the browser reports nothing",
          unlock: "phase 2: ui_events",
        },
      ],
    },
    experiments: {
      none: "No eval run in this window. Run make evals; it posts the run at the end.",
      suite: "Suite",
      timeline: "Pass rate per experiment",
      timelineNote:
        "One column per setup: repeats of one setup (same label, same hash) stack, the bar is their mean. Marks: M a model, P a prompt, C the code changed from the column before. The shaded bands are the suite's dataset: a new band, a new set of labels.",
      spent: (usd: string, time: string) => `latest setup: ${usd} a run, ${time} of tests`,
      spentNone: "Cost and time are counted from the runs after E4 (2026-11-10).",
      list: "Experiments",
      listNote: "Newest first. Pick two to compare them.",
      compare: "Compare",
      picked: "picked",
      rebuilt: "rebuilt",
      rebuiltNote: "Rebuilt from its commit: reasoning, temperature and the dirty flag are unknown.",
      dirty: "dirty",
      partial: "partial",
      pickTwo: "Pick two experiments in the list to compare them.",
      setup: "Setup",
      sameSetup: "Same setup: the same commit, prompts, models, datasets and settings.",
      flipped: "Cases that flipped",
      flippedNone: "No case changed between these two.",
      broke: "broke",
      fixed: "fixed",
      bench: "Model bench",
      benchNote: "Each role's models, from make bench.",
    },
    bench: {
      roles: { classifier: "Classifier", query_builder: "Query builder", composer: "Composer" },
      roleNote: {
        classifier: "CLASSIFIER_MODEL, scored on the classifier and clarifier cases.",
        query_builder: "QUERY_BUILDER_MODEL, scored on the query generation cases.",
        composer: "COMPOSER_MODEL, scored on the answer quality cases (and the turns, when run).",
      },
      none: "No bench run for this role in this window. Run make bench, then post it.",
      noBaseline: "No baseline run in this selection: deltas and the suggestion need one.",
      filters: "Filters",
      everySha: "every commit",
      everyVersion: "every prompt version",
      mixed: "These runs mix prompt versions or suites: pick one above to compare like with like.",
      partial: (n: number) => `${n} partial run${n === 1 ? "" : "s"} left out (a budget stop or a crash).`,
      suggestion: "Suggestion",
      suggestionNote:
        "Computed, not a decision: the cheapest model within 2 points of the baseline's pass rate, over these runs.",
      table: "Models compared",
      tableNote:
        "Pass rate: mean over the repeats, min–max beside it; a known gap counts as a miss. Latency: each run's own percentile, averaged. Tokens and cost: per run. Every call went through OpenRouter, the baseline's too.",
      scatter: "Quality vs cost",
      scatterNote: "Cost per run on a log scale. The line joins the models nothing beats on both.",
      latency: "Latency",
      latencyNote: "Model call time, p50 per run averaged; p95 on the right.",
      firstToken: "Time to first token",
      differ: "Cases that differ from the baseline",
      differNote: "Each mark is one repeat: ✓ passed, ✗ missed, · not run. Baseline first.",
      differNone: "No case differs from the baseline.",
      uncosted: (n: number) => `${n} call${n === 1 ? "" : "s"} came back without a cost: the cost is short by those.`,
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
