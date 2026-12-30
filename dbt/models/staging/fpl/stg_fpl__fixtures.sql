with

snapshots as (
    select * from {{ source('raw', 'snapshot_fixtures') }}
),

latest as (
    select *
    from snapshots
    where snapshot_date = (select max(snapshot_date) from snapshots)
),

final as (
    select
        '{{ var("current_season") }}' as season,
        cast({{ json_field('payload', 'id') }} as {{ dbt.type_int() }}) as fixture_id,
        cast({{ json_field('payload', 'event') }} as {{ dbt.type_int() }}) as gameweek,
        cast({{ json_field('payload', 'kickoff_time') }} as {{ dbt.type_timestamp() }}) as kickoff_at,
        cast({{ json_field('payload', 'team_h') }} as {{ dbt.type_int() }}) as home_team_id,
        cast({{ json_field('payload', 'team_a') }} as {{ dbt.type_int() }}) as away_team_id,
        cast({{ json_field('payload', 'team_h_difficulty') }} as {{ dbt.type_int() }}) as home_difficulty,
        cast({{ json_field('payload', 'team_a_difficulty') }} as {{ dbt.type_int() }}) as away_difficulty,
        cast({{ json_field('payload', 'team_h_score') }} as {{ dbt.type_int() }}) as home_score,
        cast({{ json_field('payload', 'team_a_score') }} as {{ dbt.type_int() }}) as away_score,
        cast({{ json_field('payload', 'finished') }} as {{ dbt.type_boolean() }}) as is_finished
    from latest
)

select * from final
