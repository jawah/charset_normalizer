from __future__ import annotations

import platform

import pytest

from charset_normalizer import from_bytes


@pytest.mark.xfail(
    platform.python_version_tuple()[0] == "3"
    and platform.python_version_tuple()[1] == "7",
    reason="Unicode database is too old for this case (Python 3.7)",
)
def test_unicode_edge_case():
    payload = b"\xef\xbb\xbf\xf0\x9f\xa9\xb3"

    best_guess = from_bytes(payload).best()

    assert (
        best_guess is not None
    ), "Payload should have given something, detection failure"
    assert best_guess.encoding == "utf_8", "UTF-8 payload wrongly detected"


def test_issue_gh520():
    """Verify that minorities does not strip basic latin characters!"""
    payload = b"/includes/webform.compon\xd2\xaants.inc/"

    best_guess = from_bytes(payload).best()

    assert (
        best_guess is not None
    ), "Payload should have given something, detection failure"
    assert "Basic Latin" in best_guess.alphabets


def test_issue_gh509():
    """Two common ASCII punctuations should render as-is."""
    payload = b");"

    best_guess = from_bytes(payload).best()

    assert (
        best_guess is not None
    ), "Payload should have given something, detection failure"
    assert "ascii" == best_guess.encoding


def test_issue_gh498():
    """This case was mistaken for utf-16-le, this should never happen again."""
    payload = b"\x84\xae\xaa\xe3\xac\xa5\xad\xe2 Microsoft Word.docx"

    best_guess = from_bytes(payload).best()

    assert (
        best_guess is not None
    ), "Payload should have given something, detection failure"
    assert "Cyrillic" in best_guess.alphabets


def test_regression_gh771_fallback_entry_on_undecodable_payload():
    chaos = b'=][;:!?*&^%$#@ (){}<>~|_+ "quoted" ' * 90
    gap_position = 512 + (len(chaos) // 5 - 512) // 2
    payload = chaos[:gap_position] + "\u00e9".encode() + chaos[gap_position:]

    results = from_bytes(payload)  # must not raise
    best_guess = results.best()

    assert best_guess is not None, "fallback machinery gave no result at all"
    assert best_guess.encoding == "utf_8", (
        f"expected the utf_8 fallback, got {best_guess.encoding}"
    )
    assert str(best_guess), "best match must decode without error"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"steps": 0},
        {"steps": -1},
        {"chunk_size": 0},
        {"chunk_size": -1},
        {"threshold": -1},
        {"threshold": 2},
        {"threshold": float("nan")},
        {"language_threshold": -1},
        {"language_threshold": 2},
        {"language_threshold": float("nan")},
    ],
)
def test_invalid_detection_parameters_are_rejected(kwargs):
    # Degenerate sampling parameters used to silently return a wrong
    # encoding (steps=-1 / chunk_size=0 detected cp1252 text as
    # utf_16_be), crash with ZeroDivisionError (steps=0), or disable
    # every chaos comparison (threshold=nan).
    payload = (
        "Café résumé naïve façade — voilà le texte français avec des accents. "
        * 20
    ).encode("cp1252")

    with pytest.raises(ValueError):
        from_bytes(payload, **kwargs)


def test_valid_detection_parameter_boundaries():
    payload = b"hello world, this is plain ascii text for detection purposes."

    assert from_bytes(payload, steps=1, chunk_size=1).best() is not None
    assert from_bytes(payload, threshold=0.0).best() is not None
    assert from_bytes(payload, threshold=1.0).best() is not None
    assert from_bytes(payload, language_threshold=0.0).best() is not None
    assert from_bytes(payload, language_threshold=1.0).best() is not None
