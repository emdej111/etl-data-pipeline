# Data Engineering Portfolio — plan i struktura projekta

Ovo je moja mapa za portfolio projekt. Radim ga **paralelno s IBM Data Engineering tečajem** — svaka faza primjenjuje ono što učim. Cilj nije "gotov" projekt, nego **javni dokaz da znam pomaknuti podatke od izvora do upotrebljivog stanja.**

Repo koji gradim: **end-to-end ETL pipeline** (extract → transform → load → schedule).

---

## 1. Cilj projekta

Napraviti automatski pipeline koji:
1. **Dohvati** podatke iz javnog izvora (API koji se mijenja)
2. **Očisti i transformira** ih (pandas)
3. **Spremi** ih u PostgreSQL (raw + clean sloj)
4. **Vrti se sam** po rasporedu (cron → kasnije Airflow)
5. **Ne duplicira** podatke pri ponovnom pokretanju (idempotentnost) + provjere kvalitete

Poslodavcu ovo pokazuje: razumijem ETL, znam SQL/sheme, pišem čist Python, i razmišljam o pouzdanosti — ne samo "radi kod".

---

## 2. Izvor podataka — odlučiti prije koda

Biram JEDAN javni izvor koji se **osvježava** (to opravdava zašto pipeline mora vrtiti automatski):

- [ ] Vremenska prognoza — OpenWeather API (besplatan) ← dobar default
- [ ] Tečajevi valuta / kripto (besplatni API-ji)
- [ ] Kvaliteta zraka / potrošnja energije
- [ ] Hrvatski otvoreni podaci (DZS, cijene goriva)

**Moj odabir:** _______________________
**API link / dokumentacija:** _______________________

> Savjet: biraj temu koja me stvarno zanima — lakše ju je braniti na razgovoru.

---

## 3. Struktura repozitorija

```
weather-data-pipeline/         (ili naziv po mom izvoru)
│
├── README.md                  ← najvažnije, regruter prvo čita ovo
├── requirements.txt           ← Python biblioteke (requests, pandas, sqlalchemy...)
├── .gitignore                 ← ne commitaj .env, __pycache__, podatke
├── .env.example               ← primjer konfiguracije (bez pravih ključeva!)
│
├── config/
│   └── config.py              ← postavke (API ključ iz env, DB veza, pragovi)
│
├── extract/
│   └── fetch_data.py          ← povuci sirove podatke s API-ja
│
├── transform/
│   └── clean_data.py          ← očisti, popravi tipove, izvedeni stupci
│
├── load/
│   ├── schema.sql             ← definicija tablica (raw + clean)
│   └── load_data.py           ← spremi u PostgreSQL
│
├── pipeline/
│   └── run_pipeline.py        ← poveže extract → transform → load
│
├── data/                      ← lokalni raw fajlovi (u .gitignore!)
│
└── tests/
    └── test_quality.py        ← provjere kvalitete podataka
```

> Uredna struktura = "razmišlja kao inženjer". Ne bacati sve skripte u jedan folder.

---

## 4. Faze rada — checklista + commit poruke

Radim po fazama, commitam POSTUPNO (povijest commitova je dokaz procesa).

### Faza 1 — Extract  *(znam već sad)*
- [ ] Napravi repo + README s planom (prije koda!)
- [ ] `requirements.txt`, `.gitignore`, `.env.example`
- [ ] `extract/fetch_data.py`: povuci s API-ja, spremi sirovo (JSON/CSV) u `data/`
- [ ] Commit: `feat: raw data extraction from API`

### Faza 2 — Transform  *(IBM: Python / pandas moduli)*
- [ ] `transform/clean_data.py`: makni duplikate, popravi tipove
- [ ] Dodaj izvedene stupce (npr. datum, kategorije, izračuni)
- [ ] Commit: `feat: data cleaning and transformation with pandas`

### Faza 3 — Load  *(tu blistam — DBA background)*
- [ ] `load/schema.sql`: dizajniraj tablice, odvoji **raw** i **clean** sloj
- [ ] `load/load_data.py`: spremi očišćene podatke u PostgreSQL
- [ ] Commit: `feat: load into PostgreSQL with staging/production schema`

### Faza 4 — Automatizacija  *(IBM: Airflow modul)*
- [ ] `pipeline/run_pipeline.py`: poveži sve korake u jedan tok
- [ ] Zakaži: prvo cron, kasnije Airflow DAG
- [ ] Commit: `feat: scheduled daily pipeline run`

### Faza 5 — Pouzdanost  *(ovo me izdvaja od prosjeka)*
- [ ] Idempotentnost: ponovni run NE duplicira redove (UPSERT / provjera prije inserta)
- [ ] `tests/test_quality.py`: jesu li podaci stigli? u očekivanom rasponu?
- [ ] Commit: `feat: idempotent runs + data quality checks`

### Faza 6 — Poliranje
- [ ] README dovrši (dijagram, screenshotovi)
- [ ] Dodaj kratak opis "što bih sljedeće" (pokazuje da razmišljam dalje)
- [ ] Commit: `docs: complete README with architecture diagram`

---

## 5. README predložak (kopiraj u repo, na engleskom)

```markdown
# Weather Data Pipeline

An end-to-end ETL pipeline that extracts weather data from a public API,
cleans and transforms it, loads it into PostgreSQL, and runs on a schedule.

## Architecture


API  →  Extract (Python)  →  Transform (pandas)  →  Load (PostgreSQL)  →  Scheduled (Airflow)


## Tech stack
- Python (requests, pandas)
- PostgreSQL
- Airflow (scheduling)
- SQLAlchemy

## What it does
- Fetches [what data] every [how often]
- Cleans and validates the data
- Stores raw and processed layers separately
- Runs idempotently — re-running never duplicates rows
- Includes basic data-quality checks

## How to run
1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add your API key
3. `python pipeline/run_pipeline.py`

## Project structure
[kratko objašnjenje foldera]

## Next steps
- [ ] Add dbt for transformations
- [ ] Deploy to cloud warehouse (BigQuery)
```

---

## 6. Kako da izgleda profesionalno

- **README je izlog** — dijagram toka, tech stack, kako pokrenuti, screenshot rezultata.
- **Commitaj postupno**, ne sve odjednom — povijest pokazuje proces.
- **Nikad ne commitaj** API ključeve ni `.env` (zato `.env.example`).
- **Uredni folderi** > jedan folder pun skripti.
- **Odvoji raw i clean sloj** — to je "staging vs production" obrazac koji DE voli vidjeti.

---

## 7. Veza s IBM tečajem

| IBM modul (otprilike)        | Faza projekta |
|------------------------------|---------------|
| Python for Data Engineering  | Faza 1–2      |
| Relational Databases / SQL   | Faza 3 (proletim — znam)|
| ETL & Data Pipelines         | Faza 2–4      |
| Airflow                      | Faza 4        |
| Spark / Big Data             | (opcijski v2 projekta) |

> Ne čekam kraj tečaja da počnem — gradim fazu čim otključam alat.

---

## 8. Sljedeći projekt (kad ovaj bude gotov)

Za "v2" nadogradnju ili drugi repo:
- Zamijeni cron → **Airflow** u potpunosti
- Zamijeni ručne transformacije → **dbt**
- Zamijeni lokalni PostgreSQL → **BigQuery** (besplatni tier)

Time projekt raste iz "junior ETL" u "moderni DE stack (dbt + Airflow + cloud)" — točno ono što piše u oglasima 2026.

---

**Zapamti:** certifikat potvrđuje da znam, projekt DOKAZUJE da znam. Regruteri gledaju projekte. Ovaj repo je moj najjači argument.
