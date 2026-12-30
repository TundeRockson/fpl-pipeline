with

snapshots as (
    select * from {{ source('raw', 'snapshot_players') }}
),

snapshot_seasons as (
    select * from {{ ref('stg_fpl__snapshot_seasons') }}
),

final as (
    select
        snapshot_seasons.season,
        snapshot_seasons.snapshot_date,
        cast({{ json_field('payload', 'id') }} as {{ dbt.type_int() }}) as player_id,
        cast({{ json_field('payload', 'code') }} as {{ dbt.type_int() }}) as player_code,
        {{ json_field('payload', 'web_name') }} as web_name,
        {{ json_field('payload', 'first_name') }} as first_name,
        {{ json_field('payload', 'second_name') }} as second_name,
        cast({{ json_field('payload', 'team') }} as {{ dbt.type_int() }}) as team_id,
        cast({{ json_field('payload', 'element_type') }} as {{ dbt.type_int() }}) as position_id,
        {{ json_field('payload', 'status') }} as status,
        cast({{ json_field('payload', 'now_cost') }} as {{ dbt.type_float() }}) / 10 as price,
        cast({{ json_field('payload', 'selected_by_percent') }} as {{ dbt.type_float() }}) as selected_by_percent,
        cast({{ json_field('payload', 'ep_next') }} as {{ dbt.type_float() }}) as fpl_expected_points_next,
        nullif({{ json_field('payload', 'news') }}, '') as news,
        cast({{ json_field('payload', 'news_added') }} as {{ dbt.type_timestamp() }}) as news_added_at,
        cast({{ json_field('payload', 'chance_of_playing_next_round') }} as {{ dbt.type_int() }}) as chance_of_playing_next_round,
        cast({{ json_field('payload', 'minutes') }} as {{ dbt.type_int() }}) as season_minutes,
        cast({{ json_field('payload', 'total_points') }} as {{ dbt.type_int() }}) as season_points
    from snapshots
    inner join snapshot_seasons
        on cast(snapshots.snapshot_date as date) = snapshot_seasons.snapshot_date
)

select * from final
