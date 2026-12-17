from aspire_ingestion.evidence_depth import body_word_count


def test_headline_does_not_count_its_header_or_repeated_title():
    title = "New consumer fragrance survey in Pakistan"
    text = f"[Cosmetics | Pakistan | Publisher] {title}\n{title}. {title}"
    assert body_word_count(text, title) == 0


def test_article_that_ends_with_headline_retains_body():
    title = "New consumer fragrance survey"
    text = f"[Cosmetics | Pakistan] {title}\n{title}. Buyers switched toward smaller bottles. {title}"
    assert body_word_count(text, title) == 5


def test_non_title_first_line_counts():
    assert (
        body_word_count(
            "The trial group changed its buying patterns.", "Quarterly review"
        )
        == 7
    )
