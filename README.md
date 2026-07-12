# RegWatch — AI-Powered Regulatory Change Monitoring for Global Finance Teams

RegWatch continuously tracks regulatory bulletins from financial authorities across
multiple jurisdictions (SEC, FCA, ESMA, RBI, MAS, etc.), uses an LLM to summarize
each update in plain English, classifies which business units / entities are
affected, scores urgency, and pushes alerts to Slack/email — with a dashboard for
compliance and finance teams to review everything in one place.

Built for MNC finance/compliance teams who currently rely on manual tracking of
regulatory bulletins across dozens of countries — a process that doesn't scale and
causes missed deadlines and inconsistent interpretation across regional teams.

## Why this matters for MNCs

Large multinationals operate under overlapping and constantly changing regulatory
regimes — IFRS updates, SOX amendments, local tax law changes, central bank
directives, ESG disclosure rules, etc. Regulatory/compliance teams often track
these manually via newsletters and legal counsel updates, which:

- Doesn't scale across many jurisdictions
- Creates inconsistent interpretation across regional finance teams
- Risks missed deadlines and non-compliance penalties
- Buries genuinely material changes in noise

RegWatch automates the first-pass triage: **ingest → summarize → classify impact →
alert**, so human compliance/legal experts spend their time on judgment calls, not
on reading every bulletin from every regulator.

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌────────────────┐     ┌───────────┐
│  Regulatory  │────▶│  Ingestion   │────▶│   LLM          │────▶│  Storage   │
│  Sources     │     │  (RSS/API)   │     │  Summarize +   │     │  (SQLite)  │
│  (SEC, FCA,  │     │              │     │  Classify      │     │            │
│  ESMA, RBI…) │     └──────────────┘     └────────────────┘     └─────┬─────┘
└─────────────┘                                                        │
                                                          ┌─────────────┼─────────────┐
                                                          ▼             ▼             ▼
                                                    ┌──────────┐ ┌───────────┐ ┌────────────┐
                                                    │ Slack /  │ │ Dashboard │ │  Digest    │
                                                    │ Email    │ │(Streamlit)│ │  Report    │
                                                    │ Alerts   │ │           │ │ (Weekly)   │
                                                    └──────────┘ └───────────┘ └────────────┘
```

## Pipeline stages

1. **Ingestion** (`src/ingestion/fetch_sources.py`) — pulls new bulletins from RSS
   feeds / APIs of regulators defined in `config/sources.yaml`. Deduplicates
   against previously seen items using a content hash stored in SQLite.

2. **Summarize + Classify** (`src/processing/summarizer.py`,
   `src/processing/classifier.py`) — calls Claude to:
   - Produce a 3-4 sentence plain-English summary
   - Extract effective date / compliance deadline
   - Classify jurisdiction, regulatory domain (tax, AML, ESG, capital markets,
     data privacy, etc.)
   - Identify which internal business units are likely affected (configurable
     mapping, e.g. "capital markets rule" → Treasury + Legal)
   - Assign an urgency score (Low / Medium / High / Critical) with reasoning

3. **Storage** (`src/storage/database.py`) — SQLite database (swap for
   Postgres/Snowflake in production) holding all processed regulatory items,
   fully queryable by jurisdiction, domain, urgency, business unit, and date.

4. **Alerts** (`src/alerts/notifier.py`) — pushes High/Critical items to Slack
   (webhook) or email immediately; everything else rolls into a daily/weekly
   digest.

5. **Dashboard** (`dashboard/app.py`) — Streamlit app for browsing, filtering, and
   searching all tracked regulatory changes.

## Project structure

```
reg-change-monitor/
├── README.md
├── requirements.txt
├── .env.example
├── config/
│   └── sources.yaml          # regulatory sources + business-unit mapping rules
├── src/
│   ├── ingestion/
│   │   └── fetch_sources.py  # RSS/API fetcher with dedup
│   ├── processing/
│   │   ├── summarizer.py     # Claude-powered summarization
│   │   └── classifier.py     # jurisdiction/domain/impact/urgency classification
│   ├── storage/
│   │   └── database.py       # SQLite schema + CRUD helpers
│   ├── alerts/
│   │   └── notifier.py       # Slack/email alerting
│   └── main.py                # orchestrates the full pipeline
├── dashboard/
│   └── app.py                 # Streamlit dashboard
├── data/
│   └── sample_regulations.json  # sample data so you can demo without live feeds
└── tests/
    └── test_classifier.py
```

## Setup

```bash
git clone <this-repo>
cd reg-change-monitor
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your ANTHROPIC_API_KEY and (optional) SLACK_WEBHOOK_URL
```

### Run the pipeline once (fetch → summarize → classify → store → alert)

```bash
python src/main.py
```

### Run against the bundled sample data (no live network needed — good for a demo)

```bash
python src/main.py --demo
```

### Launch the dashboard

```bash
streamlit run dashboard/app.py
```

### Schedule it (production)

Run `python src/main.py` on a cron / Airflow / GitHub Actions schedule (e.g. every
2 hours). A sample GitHub Actions workflow is included at
`.github/workflows/pipeline.yml` (see below).

## Configuring sources

Edit `config/sources.yaml` to add/remove regulators and map regulatory domains to
internal business units:

```yaml
sources:
  - name: "SEC Press Releases"
    url: "https://www.sec.gov/news/pressreleases.rss"
    jurisdiction: "US"
  - name: "FCA News"
    url: "https://www.fca.org.uk/news/rss.xml"
    jurisdiction: "UK"

business_unit_mapping:
  tax: ["Tax", "Treasury"]
  capital_markets: ["Treasury", "Legal", "Investor Relations"]
  data_privacy: ["Legal", "IT Security"]
  esg_disclosure: ["Sustainability", "Investor Relations", "Legal"]
  aml_kyc: ["Compliance", "Risk"]
```

## Extending this project

- Swap SQLite for Snowflake/BigQuery/Postgres for enterprise scale
- Add a RAG layer over your company's own policy documents so the LLM can note
  *specifically which internal policy* needs updating in response to a change
- Add a vector store (e.g. pgvector, Pinecone) to catch near-duplicate bulletins
  across regulators covering the same underlying rule change
- Add human-in-the-loop review/approval before alerts go out for Critical items
- Add multi-language ingestion (many regulators publish in local language only)
  with translation as a pre-processing step
- Fine-tune urgency scoring against historical examples your compliance team has
  already triaged, to calibrate the model's judgment to your organization

## Disclaimer

This is a reference implementation for a portfolio/demo project. It is **not**
a substitute for legal or compliance review — LLM-generated summaries and urgency
scores should always be validated by qualified compliance/legal professionals
before being relied upon for regulatory decisions.
