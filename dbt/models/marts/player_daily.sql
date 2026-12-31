-- one row per player per snapshot day: the prices, ownership and news that only daily snapshots keep
with

players as (
    select * from {{ ref('stg_fpl__players') }}
),

teams as (
    select * from {{ ref('stg_fpl__teams') }}
),

news as (
    select * from {{ ref('stg_news__parsed') }}
),

parsed_news as (
    select news, news_added_date, reason, body_part, expected_return_date
    from news
    where parser <> 'review'
),

joined as (
    select
        players.season,
        players.snapshot_date,
        players.player_code,
        players.player_id,
        players.web_name,
        teams.team_short_name,
        case players.position_id
            when 1 then 'GKP' when 2 then 'DEF' when 3 then 'MID' when 4 then 'FWD' when 5 then 'MGR'
        end as position,
        players.status,
        players.price,
        players.price - lag(players.price) over (
            partition by players.player_code order by players.snapshot_date
        ) as price_change,
        players.selected_by_percent,
        players.fpl_expected_points_next,
        players.chance_of_playing_next_round,
        players.news,
        players.news_added_at,
        parsed_news.reason as news_reason,
        parsed_news.body_part as news_body_part,
        parsed_news.expected_return_date as news_expected_return_date
    from players
    left join teams
        on players.season = teams.season
        and players.team_id = teams.team_id
    left join parsed_news
        on players.news = parsed_news.news
        and cast(players.news_added_at as date) = parsed_news.news_added_date
),

final as (
    select * from joined
)

select * from final
