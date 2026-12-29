from charset_normalizer import from_bytes


def test_output_updates_every_declaration_of_the_old_encoding():
    text = (
        '<meta charset="windows-1252">\n'
        '<meta http-equiv="Content-Type" content="text/html; charset=windows-1252">\n'
        "<p>" + "Voici une phrase en français, très ordinaire. " * 20 + "</p>\n"
    )

    best = from_bytes(text.encode("cp1252")).best()

    assert b"windows-1252" not in best.output()
    assert best.output().count(b'charset="utf-8"') == 1
    assert b"charset=utf-8" in best.output()
