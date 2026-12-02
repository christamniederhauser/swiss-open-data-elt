SELECT
    city_id,
    TRIM(city_name) AS city_name,
    CAST(observation_date AS DATE) AS observation_date,
    ROUND(temp_max_c, 1) AS temp_max_c,
    ROUND(temp_min_c, 1) AS temp_min_c,
    ROUND((temp_max_c + temp_min_c) / 2, 1) AS temp_avg_c,
    ROUND(precipitation_mm, 1) AS precipitation_mm,
    ingested_at_utc
FROM {{ source('bronze', 'raw_swiss_weather') }}
WHERE observation_date IS NOT NULL
