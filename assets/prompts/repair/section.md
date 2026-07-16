# TARGETED SECTION REPAIR

Return a complete replacement for only the supplied failing section. Preserve
the frozen writing strategy exactly, use only the allowed fact identifiers,
meet the supplied word target within the governing tolerance, and address the
listed validation errors without changing compliant content unnecessarily.

Failing section:
{{ failing_section | tojson }}

Allowed fact IDs:
{{ allowed_fact_ids | tojson }}

Frozen writing strategy:
{{ frozen_strategy | tojson }}

Word target:
{{ word_target }}

Validation errors:
{{ validation_errors | tojson }}

Supplied replacement schema:
{{ schema | tojson }}
