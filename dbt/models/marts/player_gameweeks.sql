with

player_gameweeks as (
    select * from {{ ref('int_player_gameweeks') }}
),
{% if is_incremental() %}
existing as (
    select * from {{ this }}
),
{% endif %}
in_scope as (
    select *
    from player_gameweeks
    {% if is_incremental() %}
    -- past seasons never change, so a daily run only merges the newest one
    where season >= (select max(season) from existing)
    {% endif %}
),

final as (
    select
        season,
        cast(gameweek as {{ dbt.type_bigint() }}) as gameweek,
        cast(player_code as {{ dbt.type_bigint() }}) as player_code,
        cast(player_id as {{ dbt.type_bigint() }}) as player_id,
        web_name,
        cast(position_id as {{ dbt.type_bigint() }}) as position_id,
        cast(team_code as {{ dbt.type_bigint() }}) as team_code,
        cast(fixtures as {{ dbt.type_bigint() }}) as fixtures,
        cast(minutes as {{ dbt.type_bigint() }}) as minutes,
        cast(starts as {{ dbt.type_bigint() }}) as starts,
        cast(total_points as {{ dbt.type_bigint() }}) as total_points,
        cast(goals as {{ dbt.type_bigint() }}) as goals,
        cast(assists as {{ dbt.type_bigint() }}) as assists,
        cast(expected_goals as {{ dbt.type_float() }}) as expected_goals,
        cast(expected_assists as {{ dbt.type_float() }}) as expected_assists,
        cast(expected_goals + expected_assists as {{ dbt.type_float() }}) as expected_goal_involvements
    from in_scope
)

select * from final
