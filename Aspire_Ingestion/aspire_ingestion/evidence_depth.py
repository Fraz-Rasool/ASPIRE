"""Measure the text available beyond the headline in each indexed passage."""

import re
import unicodedata

MIN_BODY_WORDS = 30


def normalized_title(value):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", value).casefold()))


def body_word_count(text, title):
    # Ingestion writes a context header and a shortened display title on line one.
    header, sep, body = text.partition("\n")
    if not (sep and header.startswith("[") and "]" in header):
        body = text
    words = normalized_title(body).split()
    headline = normalized_title(title).split()
    if headline:
        while words[: len(headline)] == headline:
            words = words[len(headline) :]
        while words[-len(headline) :] == headline:
            words = words[: -len(headline)]
    return len(words)
