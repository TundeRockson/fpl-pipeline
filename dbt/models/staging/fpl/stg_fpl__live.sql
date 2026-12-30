-- one row per player per gameweek this season, from the newest snapshot of that gameweek
with

snapshots as (
    select * from {{ source('raw', 'snapshot_live') }}
),

newest as (
    select
        *,
        row_number() over (partition by gameweek, record_id order by snapshot_date desc) as recency
    from snapshots
),

final as (
    select
        '{{ var("current_season") }}' as season,
        cast(gameweek as {{ dbt.type_int() }}) as gameweek,
        cast(record_id as {{ dbt.type_int() }}) as player_id,
        cast({{ json_field('payload', 'stats.minutes') }} as {{ dbt.type_int() }}) as minutes,
        cast({{ json_field('payload', 'stats.starts') }} as {{ dbt.type_int() }}) as starts,
        cast({{ json_field('payload', 'stats.total_points') }} as {{ dbt.type_int() }}) as total_points,
        cast({{ json_field('payload', 'stats.goals_scored') }} as {{ dbt.type_int() }}) as goals,
        cast({{ json_field('payload', 'stats.assists') }} as {{ dbt.type_int() }}) as assists,
        cast({{ json_field('payload', 'stats.expected_goals') }} as {{ dbt.type_float() }}) as expected_goals,
        cast({{ json_field('payload', 'stats.expected_assists') }} as {{ dbt.type_float() }}) as expected_assists,
        cast(snapshot_date as date) as snapshot_date
    from newest
    where recency = 1
)

select * from final
