{# Read one field from a JSON payload as text, in whichever warehouse is running. #}
{% macro json_field(column, key) %}
  {{ return(adapter.dispatch('json_field', 'fpl')(column, key)) }}
{% endmacro %}

{% macro duckdb__json_field(column, key) %}
  json_extract_string({{ column }}, '$.{{ key }}')
{% endmacro %}

{% macro bigquery__json_field(column, key) %}
  json_value({{ column }}, '$.{{ key }}')
{% endmacro %}
