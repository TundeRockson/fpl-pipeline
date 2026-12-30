with

snapshots as (
    select * from {{ source('raw', 'snapshot_fixtures') }}
),

snapshot_seasons as (
    select * from {{ ref('stg_fpl__snapshot_seasons') }}
),

with_season as (
    select
        snapshot_seasons.season,
        snapshots.*
    from snapshots
    inner join snapshot_seasons
        on cast(snapshots.snapshot_date as date) = snapshot_seasons.snapshot_date
),

ranked as (
    select
        *,
        max(cast(snapshot_date as date)) over (partition by season) as newest_snapshot_date
    from with_season
),

latest as (
    -- the newest snapshot of each season
    select *
    from ranked
    where cast(snapshot_date as date) = newest_snapshot_date
),

final as (
    select
        season,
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
