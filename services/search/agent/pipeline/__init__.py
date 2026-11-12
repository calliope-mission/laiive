"""The city discovery pipeline (docs/plans/city-discovery-pipeline.md).

Stage 1 finds sources, Stage 2 picks their channels, Stage 3 collects their
posts, Stage 4 reads them into drafts for the review queue, Stage 5 keeps the
books. Code owns every date, radius and dedup decision; the models only read.
"""
