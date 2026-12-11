"""Unit tests for the Phase 1 text-quality rules (no database or model needed)."""
import quality as Q


def test_propakistani_footer_is_not_pakistan_evidence():
    text = ('Chinese manufacturers are developing lifelike robots powered by AI ... Read more '
            'The post China Is Building AI Robots appeared first on ProPakistani.')
    cleaned = Q.clean_text(text)
    assert 'appeared first' not in cleaned and 'Read more' not in cleaned
    assert Q.detect_geography(cleaned)[0] == 'Unknown'
    # even without boilerplate removal, the word boundary must stop 'ProPakistani' matching
    assert Q.detect_geography('Story published by ProPakistani')[0] == 'Unknown'


def test_pakistan_geography_detected():
    assert Q.detect_geography('Bakery prices rise in Rawalpindi as flour costs climb')[0] == 'Pakistan'
    assert Q.detect_geography('Prices quoted at Rs 1,200 per kg')[0] == 'Pakistan'


def test_indian_karachi_bakery_is_not_pakistan():
    assert Q.detect_geography('FSSAI suspends licences of two Karachi Bakery units in Hyderabad, Telangana')[0] == 'Unknown'
    assert Q.detect_geography('Karachi Bakery opens outlet in Mumbai; exports to Pakistan halted')[0] == 'Pakistan'


def test_publisher_country_is_separate():
    assert Q.publisher_country('Dawn', 'https://www.dawn.com/news/1') == 'Pakistan'
    assert Q.publisher_country('ProPakistani', 'https://propakistani.pk/x') == 'Pakistan'
    assert Q.publisher_country('BBC', 'https://www.bbc.com/x') == 'Unknown'


def test_google_news_publisher_split():
    head, pub = Q.split_publisher('Highfy becomes CeraVe official partner in Pakistan - Dawn',
                                  'https://news.google.com/rss/articles/abc')
    assert head == 'Highfy becomes CeraVe official partner in Pakistan' and pub == 'Dawn'
    assert Q.split_publisher('A - B', 'https://dawn.com/x') == ('A - B', '')


def test_best_text_prefers_full_content():
    item = {'contentSnippet': 'Short teaser', 'content:encoded': '<p>' + 'Full article text. ' * 50 + '</p>'}
    assert Q.best_text(item).startswith('Full article text.') and len(Q.best_text(item)) > 500


def test_keywords_use_word_boundaries():
    assert not Q.keyword_scores('Cloud prices rose', 'Food and Beverages')     # 'rice' in 'prices'
    assert not Q.keyword_scores('cloud migration', 'Cosmetics')                 # 'oud' in 'cloud'
    assert Q.keyword_scores('Oud perfume launch in Lahore', 'Cosmetics')


def test_off_topic_and_data_type():
    assert Q.is_off_topic('Pakistani YouTube star booked for allegedly attacking women')
    assert not Q.is_off_topic('Highfy becomes CeraVe official partner in Pakistan')
    assert Q.data_type('Pakistan bill targeting toxic cosmetics advances; DRAP to regulate') == 'regulatory'
    assert Q.data_type('Fintech QistBazaar raises $1.8 million in funding') == 'financial'


def test_noise_chunks():
    assert Q.chunk_is_noise('Contents ...... 3 Introduction ...... 5 Market ...... 9 Annex ...... 12')
    assert Q.chunk_is_noise('2019 2020 2021 12.5 13.1 14.8 15.2 16.0 17.3 18.1 19.4 20.2 21.0')
    assert not Q.chunk_is_noise('The cosmetics market in Pakistan is growing as urban consumers buy more '
                                'skincare and colour cosmetics through online stores and modern retail chains.')
