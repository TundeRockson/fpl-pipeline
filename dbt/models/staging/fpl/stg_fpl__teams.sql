with

snapshots as (
    select * from {{ source('raw', 'snapshot_teams') }}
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
        cast({{ json_field('payload', 'id') }} as {{ dbt.type_int() }}) as team_id,
        cast({{ json_field('payload', 'code') }} as {{ dbt.type_int() }}) as team_code,
        {{ json_field('payload', 'name') }} as team_name,
        {{ json_field('payload', 'short_name') }} as team_short_name,
        cast({{ json_field('payload', 'strength') }} as {{ dbt.type_int() }}) as strength
    from latest
)

select * from final
