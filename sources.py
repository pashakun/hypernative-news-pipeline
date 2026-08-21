"""
RSS source configuration for the Hypernative news pipeline.
Sources are organized by bucket. Each entry includes the feed URL,
display name, bucket, and any special flags (e.g. unverified).
"""

SOURCES = [
    # -------------------------
    # Security / Exploits
    # -------------------------
    {
        "name": "Rekt News",
        "url": "https://rekt.news/rss",
        "bucket": "security",
        "unverified": False,
        "priority_entity": False,
    },
{
        "name": "Scam Sniffer",
        "url": "https://scamsniffer.io/feed",
        "bucket": "security",
        "unverified": False,
        "priority_entity": False,
    },

    # -------------------------
    # Institutional / Regulatory
    # -------------------------
    {
        "name": "DL News",
        "url": "https://www.dlnews.com/rss/",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Coin Center",
        "url": "https://www.coincenter.org/feed/",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "a16z Crypto",
        "url": "https://a16zcrypto.com/feed/",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "TRM Labs",
        "url": "https://www.trmlabs.com/post-sitemap.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": True,
    },

    # -------------------------
    # DeFi Ecosystem
    # -------------------------
    {
        "name": "CoinDesk",
        "url": "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "bucket": "defi",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Blockworks",
        "url": "https://blockworks.co/feed",
        "bucket": "defi",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "The Defiant",
        "url": "https://thedefiant.io/api/feed",
        "bucket": "defi",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Decrypt",
        "url": "https://decrypt.co/feed",
        "bucket": "defi",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Chainlink",
        "url": "https://blog.chain.link/rss/",
        "bucket": "defi",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Ethena",
        "url": "https://mirror.xyz/0x7802B489A06E0b1adCFfaD0278e06B9Cc4DF5F3/rss",
        "bucket": "defi",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Morpho",
        "url": "https://morpho.mirror.xyz/rss",
        "bucket": "defi",
        "unverified": False,
        "priority_entity": True,
    },

    # -------------------------
    # Paywalled / Preview-only
    # (headline + snippet via RSS; copy generation skipped)
    # -------------------------
    {
        "name": "Bloomberg Markets",
        "url": "https://feeds.bloomberg.com/markets/news.rss",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "Bloomberg Technology",
        "url": "https://feeds.bloomberg.com/technology/news.rss",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "Bloomberg Politics",
        "url": "https://feeds.bloomberg.com/politics/news.rss",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "WSJ Markets",
        "url": "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "WSJ Business",
        "url": "https://feeds.a.dj.com/rss/WSJcomUSBusiness.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "WSJ Tech",
        "url": "https://feeds.a.dj.com/rss/RSSWSJD.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "Financial Times",
        "url": "https://www.ft.com/rss/home",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "The Economist (Finance)",
        "url": "https://www.economist.com/finance-and-economics/rss.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "The Economist (Business)",
        "url": "https://www.economist.com/business/rss.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "The Economist (Leaders)",
        "url": "https://www.economist.com/leaders/rss.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "NYT Business",
        "url": "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "NYT Technology",
        "url": "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },
    {
        "name": "NYT Economy",
        "url": "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml",
        "bucket": "institutional",
        "unverified": False,
        "priority_entity": False,
        "paywall": True,
    },

    # -------------------------
    # L1 / L2 / Infrastructure
    # -------------------------
    {
        "name": "Ethereum Foundation",
        "url": "https://blog.ethereum.org/en/feed.xml",
        "bucket": "infrastructure",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Arbitrum",
        "url": "https://arbitrumfoundation.medium.com/feed",
        "bucket": "infrastructure",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Optimism",
        "url": "https://optimism.mirror.xyz/rss",
        "bucket": "infrastructure",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "LayerZero",
        "url": "https://layerzero.network/blog/rss.xml",
        "bucket": "infrastructure",
        "unverified": False,
        "priority_entity": False,
    },
    {
        "name": "Safe",
        "url": "https://safe.mirror.xyz/rss",
        "bucket": "infrastructure",
        "unverified": False,
        "priority_entity": True,
    },

]

# Priority entities for score escalation logic
PRIORITY_ENTITIES = [
    "aave", "morpho", "circle", "kiln", "sygnum", "bitwise",
    "trm labs", "trm", "safe", "reown", "walletconnect", "fireblocks",
]

# Competitors: articles where these are the PRIMARY subject are capped at score 2
COMPETITORS = [
    "blockaid", "cyvers", "chainalysis", "hexagate", "spherex",
    "quadrants", "matrix", "ironblocks", "forta", "blocksec", "guardrail",
]
