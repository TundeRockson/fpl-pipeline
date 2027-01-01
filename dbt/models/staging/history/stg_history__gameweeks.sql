-- one row per player per fixture, past seasons
with

source_rows as (
    select * from {{ source('raw', 'history_gameweeks') }}
),

final as (
    -- the 2025-26 file repeats some rows exactly; rows that differ are kept, so the unique test catches them
    select distinct
        season,
        cast(element as {{ dbt.type_int() }}) as player_id,
        cast(fixture as {{ dbt.type_int() }}) as fixture_id,
        -- after the 2020 pause, FPL numbered the restarted gameweeks 39 to 47 instead of 30 to 38
        case
            when season = '2019-20' and round >= 39 then round - 9
            else round
        end as gameweek,
        cast(kickoff_time as {{ dbt.type_timestamp() }}) as kickoff_at,
        cast(opponent_team as {{ dbt.type_int() }}) as opponent_team_id,
        was_home as is_home,
        minutes,
        starts,
        total_points,
        goals_scored as goals,
        assists,
        clean_sheets,
        goals_conceded,
        bonus,
        expected_goals,
        expected_assists,
        cast(value as {{ dbt.type_float() }}) / 10 as price,
        selected as managers_selecting
    from source_rows
)

select * from final
