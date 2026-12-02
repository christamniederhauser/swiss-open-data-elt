SELECT
    MD5(CONCAT(city_id, '-', observation_date)) AS weather_sk,
    city_id,
    observation_date,
    temp_min_c,
    temp_max_c,
    temp_avg_c,
    precipitation_mm,
    CASE WHEN precipitation_mm > 0.2 THEN TRUE ELSE FALSE END AS is_rainy_day
FROM {{ ref('stg_weather_daily') }}
