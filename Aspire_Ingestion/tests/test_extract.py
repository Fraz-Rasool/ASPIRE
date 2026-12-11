"""Unit tests for Phase 2 extraction helpers (no model download needed: a word tokenizer stands in)."""
import extract as X


class WordTokenizer:
    def encode(self, text, add_special_tokens=False):
        return text.split()

    def decode(self, ids, skip_special_tokens=True):
        return ' '.join(ids)


def test_chunks_respect_size_and_keep_whole_sentences():
    text = ' '.join(f'Sentence number {i} talks about bakery costs in Rawalpindi.' for i in range(60))
    chunks = X.chunk_text(text, WordTokenizer(), size=50, overlap=10)
    assert len(chunks) > 5
    assert all(len(c.split()) <= 50 for c in chunks)
    assert all(c.endswith('.') for c in chunks)                 # no sentence cut in half
    assert chunks[1].split('.')[0] in chunks[0]                  # overlap carries the last sentence forward


def test_long_unbroken_text_is_hard_split():
    chunks = X.chunk_text('word ' * 300, WordTokenizer(), size=100, overlap=20)
    assert all(len(c.split()) <= 100 for c in chunks) and len(chunks) >= 3


def test_clean_table_removes_merged_duplicates_and_placeholders():
    md = X.clean_table([['Name', 'Col2', 'Col3', 'Location'],
                        ['Indus', 'Indus', 'Indus', 'Lahore'],
                        ['Shezan<br>International', None, None, 'Lahore']])
    lines = md.splitlines()
    assert lines[0] == '|Name|Location|'
    assert '|Indus|Lahore|' in lines and '|Shezan International|Lahore|' in lines
    assert X.clean_table([['only one column'], ['x']]) == ''


def test_table_chunks_repeat_header():
    table = {'markdown': '|City|Price|\n|---|---|\n' + '\n'.join(f'|C{i}|{i}|' for i in range(100))}
    parts = X.table_chunks(table, WordTokenizer(), size=30)
    assert len(parts) > 1 and all(p.startswith('|City|Price|\n|---|---|') for p in parts)


def test_context_header():
    h = X.context_header({'domain': 'Cosmetics', 'subdomain': 'Perfumes & Fragrances', 'geography': 'Pakistan',
                          'publisher': 'Dawn', 'page': 12, 'section': 'Market > Imports', 'published_at': '2026-11-02T00:00:00'})
    assert h == '[Cosmetics › Perfumes & Fragrances | Pakistan | Dawn | p.12 | Market > Imports | 2026-11-02]'
    assert X.context_header({'domain': 'Technology', 'subdomain': 'All subdomains', 'published_at': 'unknown'}) == '[Technology]'


def test_html_extract_gets_main_text():
    body = ' '.join(['Pakistan bakery chains are opening new branches in Rawalpindi as demand grows.'] * 12)
    html = f'<html><head><title>Bakeries expand</title></head><body><nav>Home | About | Login</nav><article><h1>Bakeries expand</h1><p>{body}</p></article><footer>Copyright 2026</footer></body></html>'
    page = X.html_extract(html, 'https://example.pk/bakeries')
    assert page and 'Rawalpindi' in page['text'] and 'Login' not in page['text']
