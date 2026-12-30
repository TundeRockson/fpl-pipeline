with

source_rows as (
    select * from {{ source('raw', 'history_players') }}
),

final as (
    select
        season,
        cast(id as {{ dbt.type_int() }}) as player_id,
        cast(code as {{ dbt.type_int() }}) as player_code,
        web_name,
        first_name,
        second_name,
        cast(element_type as {{ dbt.type_int() }}) as position_id,
        cast(team as {{ dbt.type_int() }}) as team_id,
        cast(team_code as {{ dbt.type_int() }}) as team_code
    from source_rows
)

select * from final
