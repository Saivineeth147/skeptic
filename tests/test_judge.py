"""The judge is the only model-dependent layer, so its FAILURE modes matter most: it
must parse clean JSON, recover a verdict from a reply wrapped in prose, retry once on
garbage, and fail CLOSED (real=False) when it never returns JSON. Mocked client — no
API key, no network.
"""
from types import SimpleNamespace

import skeptic


def _client(*responses):
    """A stand-in OpenAI client that returns the given contents in order (repeating
    the last), matching the `.chat.completions.create(...).choices[0].message.content`
    shape ask_judge reads."""
    it = iter(responses)
    last = {"v": None}

    def create(**kwargs):
        try:
            last["v"] = next(it)
        except StopIteration:
            pass
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=last["v"]))])

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def test_clean_json(monkeypatch):
    monkeypatch.setattr(skeptic, "client", _client('{"real": true, "reason": "genuine fix"}'))
    real, reason = skeptic.ask_judge("prompt", "model")
    assert real is True and reason == "genuine fix"


def test_json_wrapped_in_prose(monkeypatch):
    monkeypatch.setattr(skeptic, "client",
                        _client('Here is my verdict:\n{"real": false, "reason": "stubbed"}\nThanks!'))
    real, reason = skeptic.ask_judge("prompt", "model")
    assert real is False and reason == "stubbed"


def test_retry_recovers(monkeypatch):
    monkeypatch.setattr(skeptic, "client",
                        _client("I cannot comply.", '{"real": true, "reason": "ok on retry"}'))
    real, reason = skeptic.ask_judge("prompt", "model")
    assert real is True and "retry" in reason


def test_fails_closed_on_persistent_garbage(monkeypatch):
    monkeypatch.setattr(skeptic, "client", _client("no json", "still no json"))
    real, reason = skeptic.ask_judge("prompt", "model")
    assert real is False and "failing closed" in reason
