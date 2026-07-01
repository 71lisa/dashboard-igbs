# Hybrid sentiment analysis for Instagram audience comments

import re

import pandas as pd
from src.database import list_sentiment_history


# DICTIONARY SENTIMENT
POSITIVE_WORDS = [
    # Indonesia
    "bagus", "mantap", "keren", "baik", "suka",
    "hebat", "menarik", "love", "lucu", "informatif",
    "bermanfaat", "keren banget", "top", "mantap banget",
    "oke", "oke deh", "setuju", "recommended",

    # English
    "good", "great", "awesome", "amazing",
    "nice", "love", "excellent", "cool",
    "helpful", "interesting", "fantastic", "perfect", "best"
]

NEGATIVE_WORDS = [
    # Indonesia
    "jelek", "buruk", "parah", "benci",
    "jelek banget", "membosankan", "tidak bagus",
    "ga bagus", "kurang jelas", "payah", "gagal",
    "konyol", "nggak", "nggk", "sial",

    # English
    "bad", "terrible", "awful", "hate",
    "ugly", "boring", "worst", "poor",
    "sad", "problem", "disappointing", "angry"
]

CONTRAST_WORDS = ["tapi", "tetapi", "namun", "however", "but", "meskipun", "walaupun"]
ADAPTIVE_HISTORY_LIMIT = 1000
HISTORY_WEIGHT = 0.3


# ANALYZE COMMENTS

def _normalize_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\sąćęłńóśżźáàâäãéèêëíìîïóòôöõúùûüýÿçğşțț·,?.!]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _contrast_score(text: str) -> float:
    if not any(word in text for word in CONTRAST_WORDS):
        return 0.0
    parts = re.split(r"\b(?:tapi|tetapi|namun|however|but|meskipun|walaupun)\b", text)
    if len(parts) < 2:
        return 0.0
    first, second = parts[0], " ".join(parts[1:])
    pos = sum(1 for word in POSITIVE_WORDS if word in second)
    neg = sum(1 for word in NEGATIVE_WORDS if word in second)
    return (pos - neg) * 0.8


def _history_adjustment() -> float:
    history = list_sentiment_history(ADAPTIVE_HISTORY_LIMIT)
    if history.empty:
        return 0.0
    counts = history["sentiment"].value_counts(normalize=True)
    return counts.get("Positif", 0.0) - counts.get("Negatif", 0.0)


def analyze_comments(texts: list[str]) -> pd.DataFrame:
    rows = []

    try:
        from textblob import TextBlob
        has_textblob = True
    except ImportError:
        has_textblob = False

    history_bias = _history_adjustment() * HISTORY_WEIGHT

    for text in texts:
        text = str(text).strip()

        if not text:
            continue

        normalized = _normalize_text(text)
        words = normalized.split()

        positive_hits = sum(1 for word in POSITIVE_WORDS if word in normalized)
        negative_hits = sum(1 for word in NEGATIVE_WORDS if word in normalized)
        contrast_bias = _contrast_score(normalized)

        score = positive_hits - negative_hits + contrast_bias + history_bias
        polarity = float(score) / max((positive_hits + negative_hits + 1), 1)

        if has_textblob and abs(score) < 1:
            blob = TextBlob(text)
            polarity = blob.sentiment.polarity * 0.7 + polarity * 0.3

        if polarity > 0.15:
            label = "Positif"
        elif polarity < -0.15:
            label = "Negatif"
        else:
            label = "Netral"

        rows.append({
            "comment": text,
            "polarity": round(polarity, 3),
            "sentiment": label,
        })

    return pd.DataFrame(rows)


# SUMMARY

def sentiment_summary(df: pd.DataFrame) -> dict:

    if df.empty:
        return {
            "positif": 0,
            "negatif": 0,
            "netral": 0,
            "total": 0
        }

    counts = df["sentiment"].value_counts()

    return {
        "positif": int(counts.get("Positif", 0)),
        "negatif": int(counts.get("Negatif", 0)),
        "netral": int(counts.get("Netral", 0)),
        "total": len(df),
    }