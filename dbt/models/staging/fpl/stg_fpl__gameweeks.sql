with

snapshots as (
    select * from {{ source('raw', 'snapshot_gameweeks') }}
),

latest as (
    select *
    from snapshots
    where snapshot_date = (select max(snapshot_date) from snapshots)
),

final as (
    select
        '{{ var("current_season") }}' as season,
        cast({{ json_field('payload', 'id') }} as {{ dbt.type_int() }}) as gameweek,
        cast({{ json_field('payload', 'deadline_time') }} as {{ dbt.type_timestamp() }}) as deadline_at,
        cast({{ json_field('payload', 'finished') }} as {{ dbt.type_boolean() }}) as is_finished
    from latest
)

select * from final
