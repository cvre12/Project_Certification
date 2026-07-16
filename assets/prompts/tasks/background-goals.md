# SECTION TASK — BACKGROUND, SIGNIFICANCE, GOALS, AND METRICS

Explain the industry problem, demand, technical bottlenecks, organizational fit, and why the project is necessary. Then define the overall objective, concrete technical goals, measurable indicators, feasibility basis, validation methods, resource conditions, and risk controls. Connect each supported metric to its technical meaning and verification method. Keep unsupported business benefits qualitative.

Business context:
{{ business_context | tojson }}

Allowed technical facts:
{{ technical_facts | tojson }}

Team context:
{{ team | tojson }}

{% if goal_presentation_strategy is defined %}
Frozen goal-presentation strategy:
{{ goal_presentation_strategy | tojson }}
{% endif %}
