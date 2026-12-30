-- which season each snapshot belongs to, from the year of that snapshot's gameweek 1 deadline
with

gameweeks as (
    select * from {{ source('raw', 'snapshot_gameweeks') }}
),

first_deadlines as (
    select
        cast(snapshot_date as date) as snapshot_date,
        extract(year from cast({{ json_field('payload', 'deadline_time') }} as {{ dbt.type_timestamp() }})) as start_year
    from gameweeks
    where cast({{ json_field('payload', 'id') }} as {{ dbt.type_int() }}) = 1
),

final as (
    select
        snapshot_date,
        cast(start_year as {{ dbt.type_string() }})
            || '-'
            || right(cast(start_year + 1 as {{ dbt.type_string() }}), 2) as season
    from first_deadlines
)

select * from final
