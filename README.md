# Swiss Open Data ELT Pipeline (Python + Snowflake + dbt)

End-to-End ELT-Datenpipeline, die Wetterdaten für Schweizer Städte extrahiert, idempotent in Snowflake lädt und mittels dbt nach der Medallion-Architektur (Bronze → Silver → Gold) modelliert.

## Architektur

```mermaid
flowchart LR
    API[Open-Meteo REST API] -->|Python + Pydantic| BRZ[(Snowflake BRONZE\nRAW_SWISS_WEATHER)]
    BRZ -->|dbt View| SLV[(Snowflake SILVER\nstg_weather_daily)]
    SLV -->|dbt Star-Schema| GLD[(Snowflake GOLD\nfct_weather_daily & dim_cities)]
```

## Highlights & Design-Entscheidungen
- **Idempotenz:** Einsatz einer temporären Staging-Tabelle kombiniert mit einem Snowflake `MERGE`-Statement verhindert Duplikate bei wiederholten Pipeline-Läufen.
- **Data Contracts:** Pydantic validiert Datentypen und plausible Wertebereiche bereits vor dem Laden in Snowflake.
- **Dimensional Modeling:** Die Gold-Schicht stellt ein Star-Schema (`fct_weather_daily`, `dim_cities`) inklusive Surrogate Keys und referenzieller Integritäts-Tests bereit.

## Setup & Ausführung

1. **Virtuelle Umgebung & Abhängigkeiten installieren:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Umgebungsvariablen konfigurieren:**
   `.env.example` nach `.env` kopieren und Snowflake-Zugangsdaten ergänzen.

3. **Extract & Load (Bronze) ausführen:**
   ```bash
   python ingestion/load_weather_bronze.py
   ```

4. **Transformation & Tests (Silver & Gold) ausführen:**
   ```bash
   cd dbt_project
   dbt run
   dbt test
   ```
