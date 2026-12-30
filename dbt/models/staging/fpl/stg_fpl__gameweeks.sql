with

snapshots as (
    select * from {{ source('raw', 'snapshot_gameweeks') }}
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
        cast({{ json_field('payload', 'id') }} as {{ dbt.type_int() }}) as gameweek,
        cast({{ json_field('payload', 'deadline_time') }} as {{ dbt.type_timestamp() }}) as deadline_at,
        cast({{ json_field('payload', 'finished') }} as {{ dbt.type_boolean() }}) as is_finished,
        cast({{ json_field('payload', 'is_current') }} as {{ dbt.type_boolean() }}) as is_current,
        cast({{ json_field('payload', 'is_next') }} as {{ dbt.type_boolean() }}) as is_next
    from latest
)

select * from final
