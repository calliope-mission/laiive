"""The weekly deeper search of a city: what turns the search agents' rows into graph writes.

The plan and the method: docs/plans/deeper-searches.md. A week's files live in a
work folder under `data/deep/<date>/`, which git ignores and the container mounts.

    snapshot   the graph's coming nights and the week's sweep reports, read only
    (agents)   one `deep-search-reader` per part of a city's scene (.claude/agents/)
    merge      twins out: against each other, the sweep and the graph
    review     verdicts by rule, one name per hall, a draft per row
    doubts     one page with every doubtful row, for the owner
    write      the kept rows into the graph, after the owner's OK
"""
