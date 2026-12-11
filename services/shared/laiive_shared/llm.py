"""The sampling knobs a chat model takes, for every service (docs/plans/done/model-bench.md)."""


def sampling(effort: str, temperature: float) -> dict:
    """A reasoning model (GPT-6 Luna, Terra) gets `reasoning_effort` and refuses
    a temperature unless the effort is "none" (a 400 on OpenAI direct); an empty
    effort (gpt-4o, the rollback) gets the temperature alone."""
    if not effort:
        return {"temperature": temperature}
    if effort == "none":
        return {"reasoning_effort": effort, "temperature": temperature}
    return {"reasoning_effort": effort}
