-- one row per player per season; player_code stays the same across seasons, player_id does not
with

history_players as (
    select * from {{ ref('stg_history__players') }}
),

current_players as (
    select * from {{ ref('stg_fpl__players') }}
),

current_teams as (
    select * from {{ ref('stg_fpl__teams') }}
),

latest_current as (
    select *
    from current_players
    where snapshot_date = (select max(snapshot_date) from current_players)
),

current_season as (
    select
        '{{ var("current_season") }}' as season,
        latest_current.player_id,
        latest_current.player_code,
        latest_current.web_name,
        latest_current.first_name,
        latest_current.second_name,
        latest_current.position_id,
        latest_current.team_id,
        current_teams.team_code
    from latest_current
    left join current_teams
        on latest_current.team_id = current_teams.team_id
),

final as (
    select season, player_id, player_code, web_name, first_name, second_name, position_id, team_id, team_code
    from history_players
    union all
    select season, player_id, player_code, web_name, first_name, second_name, position_id, team_id, team_code
    from current_season
)

select * from final
