with

source as (
    select * from {{ source('raw', 'news_parsed') }}
),

final as (
    select
        news,
        cast(added_date as date) as news_added_date,
        nullif(reason, '') as reason,
        nullif(body_part, '') as body_part,
        cast(nullif(expected_return, '') as date) as expected_return_date,
        cast(nullif(chance_of_playing, '') as {{ dbt.type_int() }}) as chance_of_playing,
        nullif(club, '') as club,
        parser,
        cast(parsed_at as {{ dbt.type_timestamp() }}) as parsed_at,
        nullif(error, '') as error
    from source
)

select * from final
