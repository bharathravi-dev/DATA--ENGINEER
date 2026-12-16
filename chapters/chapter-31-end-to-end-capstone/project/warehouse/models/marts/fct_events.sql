-- Incremental: each run rebuilds only the last few days (late events land there),
-- deleting and re-inserting them, so reruns never duplicate rows.
{{ config(materialized='incremental', unique_key='event_id', incremental_strategy='delete+insert') }}
select * from {{ ref('stg_events') }}
{% if is_incremental() %}
where event_date >= (select max(event_date) - {{ var('lookback_days') }} from {{ this }})
{% endif %}
