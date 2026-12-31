-- one row per player per snapshot day: the daily prices, ownership and news that only daily snapshots keep
-- partitioning is set here because dbt-duckdb reads partition_by as a file layout, so DuckDB must not get it
{{ config(partition_by={'field': 'snapshot_date', 'data_type': 'date', 'granularity': 'month'}
                       if target.type == 'bigquery' else none) }}
with

players as (
    select * from {{ ref('stg_fpl__players') }}
),

teams as (
    select * from {{ ref('stg_fpl__teams') }}
),

news_parsed as (
    select * from {{ ref('stg_news__parsed') }}
),
{% if is_incremental() %}
existing as (
    select * from {{ this }}
),

-- a rerun a few days into a month also redoes the month before, in case its last days changed
rebuild_from as (
    select cast({{ dbt.date_trunc('month', dbt.dateadd('day', -3, 'max(snapshot_date)')) }} as date) as first_day
    from existing
),
{% endif %}
players_in_scope as (
    select players.*
    from players
    {% if is_incremental() %}
    cross join rebuild_from
    -- a month of extra history, so the first rebuilt day still has a day before it for price_change
    where players.snapshot_date >= cast({{ dbt.dateadd('day', -31, 'rebuild_from.first_day') }} as date)
    {% endif %}
),

parsed_news as (
    -- qualified, because BigQuery reads a bare name that matches a CTE as the whole row
    select
        news_parsed.news,
        news_parsed.news_added_date,
        news_parsed.reason,
        news_parsed.body_part,
        news_parsed.expected_return_date
    from news_parsed
    where news_parsed.parser <> 'review'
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
    from players_in_scope as players
    left join teams
        on players.season = teams.season
        and players.team_id = teams.team_id
    left join parsed_news
        on players.news = parsed_news.news
        and cast(players.news_added_at as date) = parsed_news.news_added_date
),

final as (
    select joined.*
    from joined
    {% if is_incremental() %}
    cross join rebuild_from
    where joined.snapshot_date >= rebuild_from.first_day
    {% endif %}
)

select * from final
