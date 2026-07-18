---
title: Flipkart-ai
emoji: 🛒
colorFrom: indigo
colorTo: pink
sdk: docker
pinned: false
---

# Flipkart AI — E-Commerce Product Intelligence Platform

A FastAPI backend + React frontend that takes a live Flipkart product URL and runs it through five independent analysis modules — computer vision, NLP, price forecasting, and recommendations — to help a shopper decide whether a listing is trustworthy and well-priced.

**Live demo:** [huggingface.co/spaces/Jatin290/Flipkart-ai](https://huggingface.co/spaces/Jatin290/Flipkart-ai)

---

## Problem Statement

Online shoppers can't easily tell if a listing photo is genuine, if the reviews are real, or if the current price is actually a good deal. This project scrapes a live Flipkart product page and its reviews, then runs that data through independent CV, NLP, and forecasting pipelines to surface those signals in one place.

---

## Architecture

```
Flipkart Product URL
        │
        ▼
Selenium Scraper (product details + reviews, headless Chrome)
        │
        ├──► CV Module        → CLIP zero-shot image quality + image-text consistency check
        ├──► NLP Module       → RoBERTa sentiment · rule-based fake review flagging · Groq LLM summary
        ├──► Timeseries Module→ Synthetic price history + polynomial trend forecast + RSI/SMA signals
        └──► Recsys Module    → Similarity + price-based alternative product ranking
        │
        ▼
FastAPI (/api/analyze) ──► React frontend (Vite)
```

Backend and frontend are containerized separately (`Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`) and deployed together on HuggingFace Spaces, with FastAPI serving the compiled React SPA in production (`frontend_dist/` static mount).

---

## Modules — What Each One Actually Does

### 1. Scraper (`scraper/`)
Headless Selenium (Chrome) scrapes live Flipkart pages directly — no API, no static dataset. Handles:
- **Search scraping**: top 10 results for a query, with multiple CSS-selector fallback chains since Flipkart's DOM/class names change frequently and aren't stable across page variants.
- **Product detail scraping**: name, price, image, and specifications, with a regex fallback for price extraction and a JSON-LD schema fallback for description text when the specs table isn't found.
- **Review scraping**: pulls raw review text for the NLP pipeline.

This is the most fragile part of the system by nature — it depends on Flipkart's live HTML structure, so selectors need periodic maintenance.

### 2. Computer Vision (`cv/`)
Uses a **pretrained, non-fine-tuned CLIP** (`openai/clip-vit-base-patch32`) in zero-shot mode for two checks:
- **Aesthetic quality**: zero-shot classification against "professional product photo" vs. "blurry/amateur photo" prompts, combined with classical CV signals (resolution, Laplacian-variance blur detection) into a weighted overall score.
- **Image–title consistency**: zero-shot similarity between the product image and its listed title/description, flagged as a potential mismatch or wrong-listing signal below set thresholds.

No custom training or fine-tuning — this is prompt-engineered zero-shot CLIP, which is worth being upfront about.

### 3. NLP (`nlp/`)
Three separate techniques, not one model:
- **Sentiment** (`sentiment.py`): pretrained `cardiffnlp/twitter-roberta-base-sentiment-latest` classifies each review as positive/negative/neutral, aggregated into percentages.
- **Fake review detection** (`fake_detector.py`): **rule-based**, not a trained classifier. Flags reviews using spaCy POS tagging (generic praise with zero concrete product nouns), capitalization-ratio "shouting" patterns, and a spam-phrase keyword list. A rating-vs-sentiment mismatch rule exists in code but is currently disabled.
- **Summarization** (`summarizer.py`): calls the Groq API (`llama-3.1-8b-instant`) to generate a 2–3 sentence summary of the top reviews — an LLM call, not a locally trained summarization model.
- `eda.ipynb`, `sentiment_analysis.ipynb`, `summarizer.ipynb` in this folder are exploratory notebooks used to prototype these approaches before they were converted into the `.py` modules actually used by the API.

### 4. Price Forecasting (`timeseries/`)
**Important honesty note**: there is no historical price database. Since Flipkart doesn't expose price history, this module generates a synthetic 180-day price series (seeded random walk with weekend-discount and festival-sale dips) anchored to the scraped current price, then fits a degree-2 polynomial trend + weekly seasonality decomposition (NumPy, no external forecasting library) to project 14 days forward. It also computes real technical-analysis indicators (RSI, SMA-7, support/resistance) on that series to produce a buy/wait signal.

This is a legitimate demonstration of trend-fitting and technical-indicator logic, but the "forecast" is built on synthetic historical data, not real observed prices — it should be described that way, not as a live market predictor.

### 5. Recommendations (`recsys/`)
Not a trained recommendation model — uses `difflib.SequenceMatcher` string similarity between product names plus a price-advantage heuristic, weighted 70/30, to rank alternative listings from the same search results as cheaper/similar substitutes.

---

## Tech Stack

**Backend:** FastAPI, Selenium 4, Transformers (CLIP, RoBERTa), PyTorch, spaCy, OpenCV, Groq SDK, Pandas/NumPy
**Frontend:** React (Vite)
**Infra:** Docker, docker-compose, deployed on HuggingFace Spaces

---

## Honest Limitations

- Fake-review detection and recommendations are rule/heuristic-based, not learned models. Describing them as "ML-powered" would overstate it — they're transparent, debuggable heuristics, which has its own value, but it isn't classification/ranking in the ML sense.
- Price forecasting operates on synthetically generated historical data anchored to one live price point, not real historical price records.
- CV and sentiment modules use off-the-shelf pretrained models in zero-shot/inference mode — no fine-tuning was done on Flipkart-specific data.
- Scraper selectors are tightly coupled to Flipkart's current DOM and will break when Flipkart changes its frontend; multiple fallback selectors are used to reduce (not eliminate) this fragility.
- No automated tests currently cover the scraping or analysis pipelines.

---

## Project Structure

```
Flipkart-ai/
├── main.py                    # FastAPI app, routes, scraping orchestration
├── scraper/
│   ├── search_scraper.py
│   ├── product_scraper.py
│   └── review_scraper.py
├── cv/
│   └── image_quality.py       # CLIP zero-shot quality + consistency scoring
├── nlp/
│   ├── sentiment.py           # RoBERTa sentiment classification
│   ├── fake_detector.py       # Rule-based fake review flagging
│   ├── summarizer.py          # Groq LLM review summarization
│   └── *.ipynb                # Exploratory notebooks (prototyping only)
├── timeseries/
│   └── price_forecast.py      # Synthetic history + polynomial trend forecast
├── recsys/
│   └── recommender.py         # Similarity + price-based product ranking
├── frontend/                  # React (Vite) SPA
├── Dockerfile / docker-compose.yml
└── requirements.txt
```

---

## Running Locally

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
# set GROQ_API_KEY in .env
uvicorn main:app --reload

cd frontend && npm install && npm run dev
```
