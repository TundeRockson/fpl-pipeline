with

source as (
    select * from {{ source('raw', 'forecasts') }}
),

final as (
    select
        model_version,
        season,
        cast(gameweek as {{ dbt.type_int() }}) as gameweek,
        cast(deadline_at as {{ dbt.type_timestamp() }}) as deadline_at,
        cast(frozen_at as {{ dbt.type_timestamp() }}) as frozen_at,
        cast(as_of_snapshot_date as date) as as_of_snapshot_date,
        cast(player_code as {{ dbt.type_int() }}) as player_code,
        web_name,
        cast(position_id as {{ dbt.type_int() }}) as position_id,
        cast(forecast_points as {{ dbt.type_float() }}) as forecast_points,
        cast(baseline_last_4_average as {{ dbt.type_float() }}) as baseline_last_4_average,
        cast(baseline_fpl_expected_points as {{ dbt.type_float() }}) as baseline_fpl_expected_points
    from source
)

select * from final
