from __future__ import annotations

import pytest

from charset_normalizer.api import from_bytes
from charset_normalizer.models import CharsetMatch, CharsetMatches
from charset_normalizer.utils import cut_sequence_chunks, identify_sig_or_bom


@pytest.mark.parametrize(
    "payload",
    [
        b"name\x1cAlice\x1cBob\x1cCarol",
        b"name\x1dAlice\x1dBob\x1dCarol",
        b"name\x1eAlice\x1eBob\x1eCarol",
        b"name\x1fAlice\x1fBob\x1fCarol",
        # RFC 7464: each UTF-8 JSON text is preceded by RS and followed by LF.
        b'\x1e{"name":"Alice"}\n\x1e{"name":"Bob"}\n',
    ],
)
@pytest.mark.parametrize("enable_fallback", [False, True])
def test_ascii_information_separators(payload, enable_fallback):
    best_guess = from_bytes(payload, enable_fallback=enable_fallback).best()

    assert best_guess is not None
    assert best_guess.encoding == "ascii"
    assert best_guess.chaos == 0.0
    assert str(best_guess) == payload.decode("ascii")


def test_empty():
    best_guess = from_bytes(b"").best()

    assert best_guess is not None, "Empty bytes payload SHOULD NOT return None"
    assert (
        best_guess.encoding == "utf_8"
    ), "Empty bytes payload SHOULD be guessed as UTF-8 (arbitrary)"
    assert len(best_guess.alphabets) == 0, ""
    assert best_guess.multi_byte_usage == 0.0, (
        "Empty raw payload SHOULD report 0.0 multi-byte usage without dividing by zero"
    )


def test_bool_matches():
    guesses_not_empty = from_bytes(b"")
    guesses_empty = CharsetMatches([])

    assert (
        bool(guesses_not_empty) is True
    ), "Bool behaviour of CharsetMatches altered, should be True"
    assert (
        bool(guesses_empty) is False
    ), "Bool behaviour of CharsetMatches altered, should be False"


def test_matches_sort_lazily():
    payload = b"plain ascii"
    matches = CharsetMatches()
    matches.append(CharsetMatch(payload, "ascii", 0.1, False, []))
    matches.append(CharsetMatch(payload, "utf_8", 0.0, False, []))

    assert matches.best() is not None
    assert matches.best().encoding == "utf_8"
    assert matches[0].encoding == "utf_8"
    assert [match.encoding for match in matches] == ["utf_8", "ascii"]


@pytest.mark.parametrize(
    "payload, expected_encoding",
    [
        (b"\xfe\xff", "utf_16"),
        ("\uFEFF".encode("gb18030"), "gb18030"),
        ("\uFEFF".encode("utf-7"), "utf_7"),
        (b"\xef\xbb\xbf", "utf_8"),
        ("".encode("utf_32"), "utf_32"),
    ],
)
def test_empty_but_with_bom_or_sig(payload, expected_encoding):
    best_guess = from_bytes(payload).best()

    assert best_guess is not None, "Empty detection but with SIG/BOM has failed!"
    assert (
        best_guess.encoding == expected_encoding
    ), "Empty detection but with SIG/BOM is wrongly detected!"
    assert (
        best_guess.raw == payload
    ), "The RAW property should contain the original payload given for detection."
    assert best_guess.byte_order_mark is True, "The BOM/SIG property should return True"
    assert str(best_guess) == "", "The cast to str SHOULD be empty"


@pytest.mark.parametrize(
    "payload, expected_encoding",
    [
        # https://github.com/jawah/charset_normalizer/issues/633
        # we want to fallback on utf/8/16/32 if md is unhappy
        # with content anyway.
        ("▶hello".encode("utf_32"), "utf_32"),
        ("▶hello".encode("utf_16"), "utf_16"),
    ],
)
def test_md_triggered_but_with_bom_or_sig(payload, expected_encoding):
    best_guess = from_bytes(payload).best()

    assert best_guess is not None, "Detect/fallback with SIG/BOM has failed!"
    assert (
        best_guess.encoding == expected_encoding
    ), "Detection SIG/BOM is wrongly detected!"
    assert (
        best_guess.raw == payload
    ), "The RAW property should contain the original payload given for detection."
    assert best_guess.byte_order_mark is True, "The BOM/SIG property should return True"
    assert str(best_guess) == "▶hello"


@pytest.mark.parametrize(
    "payload, expected_encoding",
    [
        (
            ("\uFEFF" + "我没有埋怨，磋砣的只是一些时间。").encode("gb18030"),
            "gb18030",
        ),
        (
            "我没有埋怨，磋砣的只是一些时间。".encode("utf_32"),
            "utf_32",
        ),
        (
            "我没有埋怨，磋砣的只是一些时间。".encode("utf_8_sig"),
            "utf_8",
        ),
        (
            ("\uFEFF" + "🐕").encode("utf-7"),
            "utf_7",
        ),
    ],
)
def test_content_with_bom_or_sig(payload, expected_encoding):
    best_guess = from_bytes(payload).best()

    assert best_guess is not None, "Detection but with SIG/BOM has failed!"
    assert (
        best_guess.encoding == expected_encoding
    ), "Detection but with SIG/BOM is wrongly detected!"
    assert best_guess.byte_order_mark is True, "The BOM/SIG property should return True"


@pytest.mark.parametrize(
    "content",
    [
        ".testing",
        "-testing",
        "+testing",
    ],
)
def test_utf7_sig_content_is_stripped(content):
    """UTF-7 BOM is encoded in modified Base64 whose byte boundary can overlap
    with the next character.  Verify that the SIG is cleanly removed regardless
    of the character that follows."""
    payload = ("\ufeff" + content).encode("utf-7")
    best_guess = from_bytes(payload).best()

    assert best_guess is not None
    assert best_guess.encoding == "utf_7"
    assert best_guess.byte_order_mark is True
    assert str(best_guess) == content


@pytest.mark.parametrize(
    "payload",
    [
        b"AbAdZ pOoooOlDl mmlDoDkA lldDkeEkddA mpAlkDF",
        b"g4UsPJdfzNkGW2jwmKDGDilKGKYtpF2X.mx3MaTWL1tL7CNn5U7DeCcodKX7S3lwwJPKNjBT8etY",
        b'{"token": "g4UsPJdfzNkGW2jwmKDGDilKGKYtpF2X.mx3MaTWL1tL7CNn5U7DeCcodKX7S3lwwJPKNjBT8etY"}',
        b"81f4ab054b39cb0e12701e734077d84264308f5fc79494fc5f159fa2ebc07b73c8cc0e98e009664a20986706f90146e8eefcb929ce1f74a8eab21369fdc70198",
        b"{}",
    ],
)
def test_obviously_ascii_content(payload):
    best_guess = from_bytes(payload).best()

    assert best_guess is not None, "Dead-simple ASCII detection has failed!"
    assert (
        best_guess.encoding == "ascii"
    ), "Dead-simple ASCII detection is wrongly detected!"


@pytest.mark.parametrize(
    "payload",
    [
        "\u020d\x1b".encode(),
        "h\xe9llo world!\n".encode(),
        "我没有埋怨，磋砣的只是一些时间。".encode(),
        "Bсеки човек има право на образование. Oбразованието трябва да бъде безплатно, поне що се отнася до началното и основното образование.".encode(),
        "Bсеки човек има право на образование.".encode(),
        "(° ͜ʖ °), creepy face, smiley 😀".encode(),
        """["Financiën", "La France"]""".encode(),
        "Qu'est ce que une étoile?".encode(),
        """<?xml ?><c>Financiën</c>""".encode(),
        "😀".encode(),
    ],
)
def test_obviously_utf8_content(payload):
    best_guess = from_bytes(payload).best()

    assert best_guess is not None, "Dead-simple UTF-8 detection has failed!"
    assert (
        best_guess.encoding == "utf_8"
    ), "Dead-simple UTF-8 detection is wrongly detected!"


def test_clean_big5_without_language_evidence():
    text = "Read this note: 你好 is a greeting. Say it to a friend."
    match = from_bytes(text.encode("big5")).best()
    assert match is not None
    assert str(match) == text


def test_noisy_johab_without_language_evidence_keeps_single_byte_candidates():
    text = (
        "Le cœur a ses raisons que la raison ne connaît point. "
        "Être ou ne pas être, telle est la question. Ça alors! "
    )
    matches = from_bytes(text.encode("cp1252"))
    assert str(matches["cp1252"]) == text


def test_mb_cutting_chk():
    # This payload should be wrongfully split and the autofix should ran automatically
    # on chunks extraction.
    payload = (
        b"\xbf\xaa\xbb\xe7\xc0\xfb    \xbf\xb9\xbc\xf6 "
        b"   \xbf\xac\xb1\xb8\xc0\xda\xb5\xe9\xc0\xba  \xba\xb9\xc0\xbd\xbc\xad\xb3\xaa "
        * 128
    )

    guesses = from_bytes(payload, cp_isolation=["cp949"])
    best_guess = guesses.best()

    assert len(guesses) == 1, "cp isolation is set and given seq should be clear CP949!"
    assert best_guess.encoding == "cp949"


@pytest.mark.parametrize(
    "encoding, content",
    [
        ("iso2022_jp", "日本語の文章を正しく検出します。" * 400),
        ("iso2022_kr", "한국어 문장을 올바르게 감지합니다. " * 400),
    ],
    ids=["iso2022-jp", "iso2022-kr"],
)
def test_stateful_multibyte_sampling(encoding, content):
    best_guess = from_bytes(content.encode(encoding)).best()

    assert best_guess is not None
    assert best_guess.encoding == encoding
    assert str(best_guess) == content


@pytest.mark.parametrize(
    "content",
    [
        "日本語の文章を正しく検出します。" * 400,
        "我没有埋怨，磋砣的只是一些时间。" * 400,
    ],
    ids=["japanese", "chinese"],
)
def test_utf7_sig_stateful_sampling(content):
    payload = ("\ufeff" + content).encode("utf_7")
    best_guess = from_bytes(payload).best()

    assert best_guess is not None
    assert best_guess.encoding == "utf_7"
    assert best_guess.bom is True
    assert str(best_guess) == content


@pytest.mark.parametrize(
    "content",
    [
        "\x00Hello",
        "\x1bHello",
        "\x1b" + "Hello world! " * 300,
    ],
    ids=["short-nul", "short-esc", "multi-step-esc"],
)
def test_utf7_sig_samples_from_start_of_decoded_payload(content):
    payload = ("\ufeff" + content).encode("utf_7")

    assert from_bytes(payload, cp_isolation=["utf_7"]).best() is None
    best_guess = from_bytes(payload).best()
    assert best_guess is None or best_guess.encoding != "utf_7"


def test_utf7_sig_chunks_align_after_bom():
    payload = ("\ufeff" + "AB").encode("utf_7")
    _, sig_payload = identify_sig_or_bom(payload)
    decoded = payload.decode("utf_7")[1:]

    chunks = list(
        cut_sequence_chunks(
            payload,
            "utf_7",
            range(len(sig_payload), len(payload), len(payload)),
            len(payload),
            True,
            True,
            sig_payload,
            True,
            decoded,
        )
    )
    assert chunks == ["AB"]

    long_content = "Hello world! " * 300
    long_payload = ("\ufeff" + long_content).encode("utf_7")
    _, long_sig = identify_sig_or_bom(long_payload)
    long_decoded = long_payload.decode("utf_7")[1:]
    long_chunks = list(
        cut_sequence_chunks(
            long_payload,
            "utf_7",
            range(len(long_sig), len(long_payload), int(len(long_payload) / 5)),
            512,
            True,
            True,
            long_sig,
            True,
            long_decoded,
        )
    )
    assert long_chunks[0].startswith("Hello world!")

    bom_only = b"+/v8"
    empty_chunks = list(
        cut_sequence_chunks(
            bom_only,
            "utf_7",
            range(len(bom_only), len(bom_only), len(bom_only)),
            len(bom_only),
            True,
            True,
            bom_only,
            True,
            "",
        )
    )
    assert empty_chunks == []


def test_utf8_sig_overrides_misleading_declaration():
    content = '<meta charset="cp1252"> café déjà vu'
    best_guess = from_bytes(content.encode("utf_8_sig")).best()

    assert best_guess is not None
    assert best_guess.encoding == "utf_8"
    assert str(best_guess) == content


def test_ansi_escape_falls_back_to_unicode():
    content = "\x1b[31mred text\x1b[0m"
    best_guess = from_bytes(content.encode()).best()

    assert best_guess is not None
    assert best_guess.encoding == "utf_8"
    assert str(best_guess) == content


def test_alphabets_property():
    best_guess = from_bytes("😀 Hello World! How affairs are going? 😀".encode()).best()

    assert "Basic Latin" in best_guess.alphabets
    assert "Emoticons" in best_guess.alphabets
    assert best_guess.alphabets.count("Basic Latin") == 1


def test_doc_example_short_cp1251():
    best_guess = from_bytes(
        "Bсеки човек има право на образование.".encode("cp1251")
    ).best()

    assert best_guess.encoding == "cp1251"


def test_direct_cmp_charset_match():
    best_guess = from_bytes("😀 Hello World! How affairs are going? 😀".encode()).best()

    assert best_guess == "utf_8"
    assert best_guess == "utf-8"
    assert best_guess != 8
    assert best_guess != None


def test_match_equality_with_arbitrary_string():
    """CharsetMatch.__eq__ must be total: comparing to a string that is not a
    known encoding alias returns False, it does not raise (data-model /
    membership contract)."""
    best_guess = from_bytes(b"Hello world plain ascii text here.").best()
    assert best_guess is not None

    # Valid encoding aliases still compare as before.
    assert best_guess == best_guess.encoding
    assert (best_guess == "utf-16") is False

    # Arbitrary strings (not codec aliases) must compare unequal, not raise.
    assert (best_guess == "not-a-real-encoding") is False
    assert (best_guess == "hello") is False
    assert (best_guess == 123) is False

    # Membership relies on __eq__, so this must not raise either.
    assert "not-a-real-encoding" not in [best_guess]
