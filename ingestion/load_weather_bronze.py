import logging
import os
from datetime import datetime, timezone
import pandas as pd
import requests
import snowflake.connector
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from snowflake.connector.pandas_tools import write_pandas

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

SWISS_CITIES = [
    {"city_id": "BS", "city_name": "Basel", "lat": 47.5596, "lon": 7.5886},
    {"city_id": "ZH", "city_name": "Zürich", "lat": 47.3769, "lon": 8.5417},
    {"city_id": "BE", "city_name": "Bern", "lat": 46.9480, "lon": 7.4474},
]

class DailyWeatherRecord(BaseModel):
    city_id: str
    city_name: str
    observation_date: str
    temp_max_c: float = Field(..., ge=-50, le=55)
    temp_min_c: float = Field(..., ge=-50, le=55)
    precipitation_mm: float = Field(..., ge=0)
    ingested_at_utc: str

def fetch_weather_data(days: int = 14) -> pd.DataFrame:
    records: list[dict] = []
    ingested_ts = datetime.now(timezone.utc).isoformat()

    for city in SWISS_CITIES:
        url = (
            f"https://open-meteo.com"
            f"?latitude={city['lat']}&longitude={city['lon']}"
            f"&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
            f"&past_days={days}&forecast_days=1&timezone=Europe%2FZurich"
        )
        logger.info("Lade Wetterdaten für %s ...", city["city_name"])
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        daily = response.json()["daily"]

        for i, date_str in enumerate(daily["time"]):
            validated = DailyWeatherRecord(
                city_id=city["city_id"],
                city_name=city["city_name"],
                observation_date=date_str,
                temp_max_c=daily["temperature_2m_max"][i],
                temp_min_c=daily["temperature_2m_min"][i],
                precipitation_mm=daily["precipitation_sum"][i],
                ingested_at_utc=ingested_ts,
            )
            records.append(validated.model_dump())

    df = pd.DataFrame(records)
    df.columns = [col.upper() for col in df.columns]
    return df

def load_idempotent_to_snowflake(df: pd.DataFrame) -> None:
    load_dotenv()
    conn = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
    )
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS RAW_SWISS_WEATHER (
                CITY_ID VARCHAR(10),
                CITY_NAME VARCHAR(50),
                OBSERVATION_DATE DATE,
                TEMP_MAX_C FLOAT,
                TEMP_MIN_C FLOAT,
                PRECIPITATION_MM FLOAT,
                INGESTED_AT_UTC TIMESTAMP_TZ,
                PRIMARY KEY (CITY_ID, OBSERVATION_DATE)
            )
        """)
        cur.execute("CREATE OR REPLACE TEMPORARY TABLE STG_RAW_WEATHER LIKE RAW_SWISS_WEATHER")
        success, _, nrows, _ = write_pandas(conn, df, "STG_RAW_WEATHER")
        if not success:
            raise RuntimeError("Fehler beim Schreiben in die Staging-Tabelle.")
        logger.info("%s Zeilen in temporäre Staging-Tabelle geladen.", nrows)

        cur.execute("""
            MERGE INTO RAW_SWISS_WEATHER AS target
            USING STG_RAW_WEATHER AS src
            ON target.CITY_ID = src.CITY_ID AND target.OBSERVATION_DATE = src.OBSERVATION_DATE
            WHEN MATCHED THEN UPDATE SET
                target.TEMP_MAX_C = src.TEMP_MAX_C,
                target.TEMP_MIN_C = src.TEMP_MIN_C,
                target.PRECIPITATION_MM = src.PRECIPITATION_MM,
                target.INGESTED_AT_UTC = src.INGESTED_AT_UTC
            WHEN NOT MATCHED THEN INSERT (
                CITY_ID, CITY_NAME, OBSERVATION_DATE,
                TEMP_MAX_C, TEMP_MIN_C, PRECIPITATION_MM, INGESTED_AT_UTC
            ) VALUES (
                src.CITY_ID, src.CITY_NAME, src.OBSERVATION_DATE,
                src.TEMP_MAX_C, src.TEMP_MIN_C, src.PRECIPITATION_MM, src.INGESTED_AT_UTC
            )
        """)
        logger.info("MERGE erfolgreich abgeschlossen. Bronze-Schicht aktualisiert.")
    finally:
        conn.close()

if __name__ == "__main__":
    weather_df = fetch_weather_data(days=14)
    load_idempotent_to_snowflake(weather_df)
