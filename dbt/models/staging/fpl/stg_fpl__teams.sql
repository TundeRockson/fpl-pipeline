with

snapshots as (
    select * from {{ source('raw', 'snapshot_teams') }}
),

latest as (
    select *
    from snapshots
    where snapshot_date = (select max(snapshot_date) from snapshots)
),

final as (
    select
        '{{ var("current_season") }}' as season,
        cast({{ json_field('payload', 'id') }} as {{ dbt.type_int() }}) as team_id,
        cast({{ json_field('payload', 'code') }} as {{ dbt.type_int() }}) as team_code,
        {{ json_field('payload', 'name') }} as team_name,
        {{ json_field('payload', 'short_name') }} as team_short_name,
        cast({{ json_field('payload', 'strength') }} as {{ dbt.type_int() }}) as strength
    from latest
)

select * from final
