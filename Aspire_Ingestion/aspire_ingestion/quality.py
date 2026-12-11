"""Text quality rules for ASPIRE ingestion (Phase 1).

Pure functions only, so they can be unit-tested without a database or model:
  - best_text()          pick the fullest text field an RSS item provides
  - strip_boilerplate()  remove feed/CMS boilerplate ("The post ... appeared first on ...")
  - split_publisher()    separate "Headline - Publisher" (Google News style)
  - detect_geography()   evidence geography from the article text, not the publisher name
  - publisher_country()  where the publisher is based (kept separate from evidence geography)
  - keyword_scores()     domain/subdomain keyword hits used by the relevance gate
  - is_off_topic()       politics/sport/crime/celebrity signals
  - data_type()          SRS FR-4 "type" metadata (trend, competitor, consumer, ...)
  - chunk_is_noise()     drop table-of-contents, reference lists and number-only chunks
"""
import re
from html import unescape
from urllib.parse import urlsplit

# ---------------------------------------------------------------- text fields
TEXT_FIELDS = ['text_or_summary', 'content:encodedSnippet', 'content:encoded', 'contentSnippet',
               'content', 'description', 'summary']


def html_to_text(s):
    s = re.sub(r'(?is)<(script|style).*?</\1>', ' ', str(s or ''))
    s = re.sub(r'(?i)<br\s*/?>|</p>|</li>|</h\d>', '\n', s)
    s = unescape(re.sub(r'<[^>]+>', ' ', s)).replace('\xa0', ' ')
    s = re.sub(r'[ \t\r\f\v]+', ' ', s)
    return re.sub(r'\n\s*\n+', '\n', s).strip()


def best_text(item):
    """Feeds such as Tribune, ProPakistani and Dawn put the full article in content:encoded
    while contentSnippet holds only ~120-250 characters. Use the longest cleaned field."""
    candidates = [html_to_text(item.get(k, '')) for k in TEXT_FIELDS if item.get(k)]
    return max(candidates, key=len, default='')


# ---------------------------------------------------------------- boilerplate
BOILERPLATE = [
    r'The post .{0,400}? appeared first on [^.\n]{1,80}\.?',          # WordPress feed footer
    r'The article .{0,300}? was originally published on [^.\n]{1,80}\.?',
    r'\[(?:…|\.\.\.|&hellip;)\]',                                       # [...] truncation marker
    r'(?i)\b(?:read more|continue reading|read the full (?:story|article)|click here[^.\n]*|'
    r'follow us on [^.\n]*|subscribe (?:to|now)[^.\n]*|sign up for [^.\n]*newsletter[^.\n]*|'
    r'share this (?:article|story)|all rights reserved[^.\n]*|copyright ©?[^.\n]*)',
    r'(?i)\bphoto(?:graph)?\s*:\s*(?:file|reuters|afp|ap|app|online)\b',
    r'(?i)^\s*(?:advertisement|sponsored)\s*$',
]


def strip_boilerplate(text):
    out = str(text or '')
    for pattern in BOILERPLATE:
        out = re.sub(pattern, ' ', out, flags=re.M)
    out = re.sub(r'\s*(?:…|\.\.\.)\s*$', '', out)  # trailing ellipsis left by truncated snippets
    out = re.sub(r'[ \t]+', ' ', out)
    return re.sub(r'\s*\n\s*', '\n', out).strip()


def clean_text(text):
    return re.sub(r'\s+', ' ', strip_boilerplate(html_to_text(text))).strip()


# ---------------------------------------------------------------- publishers
def split_publisher(title, url=''):
    """Google News titles end with ' - Publisher'. Return (headline, publisher)."""
    title = str(title or '').strip()
    host = urlsplit(str(url or '')).netloc.lower()
    if 'news.google.' in host and ' - ' in title:
        head, pub = title.rsplit(' - ', 1)
        if 0 < len(pub) <= 80:
            return head.strip(), pub.strip()
    return title, ''


PK_PUBLISHERS = re.compile(
    r'dawn|express tribune|tribune\.com\.pk|propakistani|business recorder|brecorder|arab news pk|'
    r'arabnews\.pk|geo\.tv|geo news|the news international|thenews\.com\.pk|friday times|'
    r'pakistan today|profit by pakistan today|digital pakistan|pakobserver|pakistan observer|'
    r'nation\.com\.pk|the nation|samaa|aaj news|dunya|mettis|biz today|chitral today|app\.com\.pk|'
    r'associated press of pakistan|radio pakistan|techjuice|mangobaaz|hum news|bol news', re.I)


def publisher_country(publisher='', url='', source=None):
    text = ' '.join([publisher or '', urlsplit(str(url or '')).netloc, (source or {}).get('name', '')])
    if re.search(r'\.pk\b', urlsplit(str(url or '')).netloc) or PK_PUBLISHERS.search(text):
        return 'Pakistan'
    return 'Unknown'


# ---------------------------------------------------------------- geography
PK_TERMS = re.compile(
    r'\b(?:pakistan|pakistani|pakistanis|karachi|lahore|islamabad|rawalpindi|faisalabad|peshawar|'
    r'quetta|multan|sialkot|gujranwala|sindh|khyber pakhtunkhwa|balochistan|gilgit|azad kashmir|'
    r'pkr|rupees? \d|rs\.? ?\d[\d,]*|secp|state bank of pakistan|sbp|fbr|drap|psqca|pta|punjab food authority)\b',
    re.I)
EXPLICIT_PK = re.compile(r'\b(?:pakistan|pakistani|pakistanis)\b', re.I)
INDIA_TERMS = re.compile(r'\b(?:india|indian|mumbai|delhi|telangana|pune|bengaluru|chennai|fssai|kolkata)\b', re.I)


def detect_geography(text):
    """Evidence geography from the article body. Word boundaries stop 'ProPakistani' from
    matching, and Indian place names (e.g. 'Karachi Bakery' outlets in Hyderabad, India)
    do not count as Pakistan unless Pakistan itself is named."""
    text = str(text or '')
    hits = PK_TERMS.findall(text)
    if not hits:
        return 'Unknown', 0
    if INDIA_TERMS.search(text) and not EXPLICIT_PK.search(text):
        return 'Unknown', 0
    return 'Pakistan', len(hits)


# ---------------------------------------------------------------- domain vocabulary
SUBDOMAINS = {
    'Cosmetics': {
        'Skincare & Dermatological Products': (
            r'skin ?care|skin cream|moisturi[sz]er|serum|sunscreen|spf|dermatolog|acne|whitening cream|'
            r'face wash|cleanser|lotion|anti-?ageing|anti-?aging',
            'Skincare and dermatological products: creams, serums, sunscreen, face wash, whitening and '
            'anti-ageing products, their brands, prices, sales, ingredients and regulation.'),
        'Makeup & Beauty Products': (
            r'make-?up|cosmetics?|lipstick|foundation|mascara|eyeliner|blush|nail polish|beauty brand|'
            r'beauty products?|beauty industry|beauty retail|salon|beauty|ysl|yves saint laurent|l.?or[ée]al|maybelline|'
            r'sephora|est[ée]e lauder|nivea|lakm[ée]|garnier|revlon|mac cosmetics|luxury brands?',
            'Makeup and beauty products: cosmetics brands, lipstick, foundation, beauty retail stores, '
            'product launches, beauty industry market size and consumer demand.'),
        'Perfumes & Fragrances': (
            r'perfumes?|fragrances?|attar|ittar|oud|cologne|eau de|scents?|deodorant|body mist',
            'Perfumes and fragrances: perfume brands, attar and oud, fragrance launches, prices, perfume '
            'retail and e-commerce, imported versus local fragrance market and consumer preferences.'),
        'Haircare & Personal Grooming': (
            r'hair ?care|shampoo|conditioner|hair oil|hair colou?r|hair dye|grooming|razor|shaving|'
            r'beard|personal care|toiletr|soap',
            'Haircare and personal grooming: shampoo, hair oil, hair colour, shaving and grooming, soap '
            'and personal care products, brands, prices and sales.'),
    },
    'Technology': {
        'AI & Generative AI': (
            r'artificial intelligence|\bai\b|generative|genai|machine learning|llm|chatgpt|openai|'
            r'gemini|chatbot|neural|deep learning|automation',
            'Artificial intelligence and generative AI: AI startups, AI products, machine learning, '
            'chatbots, adoption of AI by businesses, AI investment and AI regulation.'),
        'SaaS & Business Software': (
            r'\bsaas\b|software|cloud|subscription|erp|crm|invoic|accounting software|fintech|'
            r'digital payments?|startup|start-up|app\b|platform|it exports?|it sector|freelanc',
            'SaaS and business software: cloud software, invoicing and accounting apps, fintech and '
            'digital payments, software startups, IT exports, pricing and adoption by small businesses.'),
        'Cybersecurity': (
            r'cyber|ransomware|malware|phishing|data breach|hack|vulnerabilit|cve-|encryption|'
            r'information security|threat actor|ddos',
            'Cybersecurity: cyber attacks, ransomware, data breaches, vulnerabilities, security '
            'products and services, and security regulation for businesses.'),
        'Consumer Technology & Smart Devices': (
            r'smartphones?|mobile phones?|iphone|android|samsung|xiaomi|laptop|tablet|smart ?home|'
            r'wearable|smartwatch|gadget|telecom|5g|4g|broadband|pta|consumer electronics|chip',
            'Consumer technology and smart devices: smartphones, laptops, smart home devices, '
            'wearables, telecom and broadband services, device launches and prices.'),
    },
    'Food and Beverages': {
        'Restaurants & Food Services': (
            r'restaurants?|bakery|bakeries|bakers?|cafe|café|eatery|food outlet|fast food|dining|'
            r'catering|food delivery|foodpanda|sweets? shop|takeaway|food street|dhaba',
            'Restaurants and food services: bakeries, cafes, restaurants, food outlets, food delivery, '
            'opening branches, food business costs, customer demand and food authority rules.'),
        'Packaged & Processed Food': (
            r'food|foods|packaged food|processed food|food processing|fmcg|snacks?|biscuits?|confectioner|'
            r'grocery|groceries|supermarkets?|private label|cpg|ultra-processed|upf|'
            r'flour|wheat|sugar|cooking oil|ghee|rice|dairy|milk|meat|poultry|food prices?|food inflation',
            'Packaged and processed food: food processing industry, FMCG brands, flour, wheat, sugar, '
            'cooking oil, dairy, food prices and inflation, supply and imports.'),
        'Beverages & Drinks': (
            r'beverages?|drinks?|juice|soft drinks?|cola|tea\b|coffee|bottled water|energy drink|'
            r'beer|brew(?:er|ery|ing)?|alcohol|alcohol-free|spirits|wine|'
            r'dairy drink|carbonated',
            'Beverages and drinks: soft drinks, juices, tea, coffee, bottled water and energy drinks, '
            'beverage brands, prices, sales and consumer trends.'),
        'Healthy, Organic & Functional Food': (
            r'organic|healthy food|health food|functional food|nutrition|fortif|protein|vegan|'
            r'plant-based|halal|food safety|nutri-score|sugar tax',
            'Healthy, organic and functional food: nutrition, food fortification, organic and halal '
            'food, plant-based products, food safety and health regulation.'),
    },
}
DOMAIN_ALIASES = {'Food & Beverages': 'Food and Beverages', 'Food and Beverage': 'Food and Beverages'}


def norm_domain(domain):
    return DOMAIN_ALIASES.get(str(domain or '').strip(), str(domain or '').strip())


def keyword_scores(text, domain=None):
    """Return {(domain, subdomain): hit_count} for one domain or all domains."""
    text = str(text or '').lower()
    domains = [norm_domain(domain)] if domain and norm_domain(domain) in SUBDOMAINS else list(SUBDOMAINS)
    out = {}
    for d in domains:
        for sub, (pattern, _) in SUBDOMAINS[d].items():
            # Leading word boundary: 'rice' must not match 'price', 'oud' not 'cloud'.
            n = len(re.findall(r'\b(?:' + pattern + ')', text))
            if n:
                out[(d, sub)] = n
    return out


def prototypes():
    """(domain, subdomain, description) used for embedding similarity in the relevance gate."""
    return [(d, s, desc) for d, subs in SUBDOMAINS.items() for s, (_, desc) in subs.items()]


OFF_TOPIC = re.compile(
    r'\b(?:cricket|hockey|football|wicket|t20|odi|test match|olympic|squash|'
    r'election|imran khan|pti\b|pml-?n|ppp\b|parliament(?:arian)?|senate|cabinet|regime|'
    r'army chief|militant|militants|terroris|insurgen|taliban|airstrike|missile|'
    r'police|arrested|booked for|murder|killed|dead|died|injured|molest|abduct|kidnap|'
    r'snow leopard|wildlife|polio|earthquake|flood victims|celebrity|actress|actor|wedding|'
    r'divorce|youtuber|tiktoker|content creators?|drama serial|bollywood)\b', re.I)


def is_off_topic(text):
    return len(OFF_TOPIC.findall(str(text or '')))


# ---------------------------------------------------------------- FR-4 data type
DATA_TYPES = [
    ('regulatory', r'regulat|\blaw\b|\bbill\b|\bban(?:s|ned)?\b|\btax(?:es)?\b|duty|tariff|policy|'
                   r'authority|compliance|licen[cs]e|secp|sbp|fbr|drap|psqca|standard'),
    ('financial', r'revenue|sales|profit|earnings|\bprices?\b|costs?\b|inflation|investment|funding|'
                  r'raises|\bipo\b|valuation|exports?|imports?|\$\d|rs\.? ?\d|billion|million'),
    ('competitor', r'launch(?:es|ed)?|enters|partner(?:s|ship)?|acquir|acquisition|opens|outlet|'
                   r'expan(?:d|sion)|rival|competit|market share|brand'),
    ('consumer', r'consumers?|shoppers?|customers?|buyers?|demand|survey|preferen|households?|'
                 r'purchasing power|footfall'),
    ('innovation', r'innovat|new product|patent|research|r&d|technology|ingredient|formulat|prototype'),
    ('trend', r'trends?|growth|grow(?:s|ing)|boom|rise|rising|decline|forecast|outlook|market size'),
]


def data_type(text):
    text = str(text or '').lower()
    scores = [(len(re.findall(r'\b(?:' + p + ')', text)), name) for name, p in DATA_TYPES]
    best = max(scores)
    return best[1] if best[0] else 'trend'


# ---------------------------------------------------------------- chunk noise
def chunk_is_noise(text):
    """Table-of-contents lines, reference lists and number grids carry no evidence."""
    t = str(text or '')
    words = re.findall(r'[A-Za-z]{2,}', t)
    if len(words) < 15:
        return True
    letters = sum(ch.isalpha() for ch in t)
    if letters / max(len(t), 1) < 0.55:
        return True
    if len(re.findall(r'\.{5,}|…{2,}', t)) >= 3:           # dot leaders in a contents page
        return True
    if len(re.findall(r'https?://|doi\.org|et al\.', t)) >= 4:  # reference list
        return True
    return False
