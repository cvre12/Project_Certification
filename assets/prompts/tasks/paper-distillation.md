<paper_distillation_task>
  <source_scope>One cleaned, page-aware paper chunk.</source_scope>
  <allowed_output>Technical facts, technical terms, and prohibited metadata.</allowed_output>
  <forbidden_output>Report prose, layout instructions, inferred organizations, and Humanizer output.</forbidden_output>
  <provenance_rule>Every accepted fact requires source pages from this chunk.</provenance_rule>
  <response_contract>Return only the supplied JSON Schema.</response_contract>
</paper_distillation_task>
