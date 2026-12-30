-- one row per player per gameweek across every season; double gameweeks are summed
with

history_gameweeks as (
    select * from {{ ref('stg_history__gameweeks') }}
),

current_gameweeks as (
    select * from {{ ref('stg_fpl__live') }}
),

players as (
    select * from {{ ref('int_players') }}
),

history_by_gameweek as (
    -- past seasons our own snapshots don't cover
    select
        season,
        player_id,
        gameweek,
        count(*) as fixtures,
        sum(minutes) as minutes,
        sum(starts) as starts,
        sum(total_points) as total_points,
        sum(goals) as goals,
        sum(assists) as assists,
        sum(expected_goals) as expected_goals,
        sum(expected_assists) as expected_assists
    from history_gameweeks
    where season not in (select distinct season from current_gameweeks)
    group by season, player_id, gameweek
),

current_by_gameweek as (
    select
        season,
        player_id,
        gameweek,
        cast(null as {{ dbt.type_int() }}) as fixtures,
        minutes,
        starts,
        total_points,
        goals,
        assists,
        expected_goals,
        expected_assists
    from current_gameweeks
),

all_gameweeks as (
    select * from history_by_gameweek
    union all
    select * from current_by_gameweek
),

final as (
    select
        all_gameweeks.season,
        all_gameweeks.gameweek,
        players.player_code,
        all_gameweeks.player_id,
        players.web_name,
        players.position_id,
        players.team_code,
        all_gameweeks.fixtures,
        all_gameweeks.minutes,
        all_gameweeks.starts,
        all_gameweeks.total_points,
        all_gameweeks.goals,
        all_gameweeks.assists,
        all_gameweeks.expected_goals,
        all_gameweeks.expected_assists
    from all_gameweeks
    left join players
        on all_gameweeks.season = players.season
        and all_gameweeks.player_id = players.player_id
)

select * from final
