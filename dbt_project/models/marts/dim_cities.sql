SELECT DISTINCT
    city_id,
    city_name,
    'Switzerland' AS country
FROM {{ ref('stg_weather_daily') }}
