from textkit.slug import slugify


def test_basic():
    assert slugify("Hello World") == "hello-world"


def test_punctuation_removed():
    assert slugify("Hello, World!") == "hello-world"


def test_collapses_and_trims():
    assert slugify("  --Hello   World--  ") == "hello-world"


def test_keeps_hebrew():
    assert slugify("שלום עולם") == "שלום-עולם"
