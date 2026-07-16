<agent_instructions>
  <skill_routing>
    <required_skill>humanizer</required_skill>
    <policy_reference>assets/prompts/common/humanizer-policy.xml</policy_reference>
    <route language="English" content="final-report-narrative">
      <instruction>Use Humanizer only when creating, rewriting, repairing, or reviewing English prose that will appear as final-report narrative.</instruction>
      <included_operations>
        <operation>create</operation>
        <operation>rewrite</operation>
        <operation>repair</operation>
        <operation>review</operation>
      </included_operations>
      <excluded_artifacts>
        <artifact>Python</artifact>
        <artifact>Typst</artifact>
        <artifact>JSON keys</artifact>
        <artifact>schema IDs</artifact>
        <artifact>fact IDs</artifact>
        <artifact>hashes</artifact>
        <artifact>paths</artifact>
        <artifact>control fields</artifact>
      </excluded_artifacts>
      <output_contract status="candidate">
        <instruction>Never accept Humanizer output directly as final report content.</instruction>
        <required_validation>
          <check>language</check>
          <check>pronouns</check>
          <check>dates-and-times</check>
          <check>organizations</check>
          <check>quantities</check>
          <check>facts-and-fact-ids</check>
          <check>schema</check>
        </required_validation>
      </output_contract>
    </route>
  </skill_routing>
  <pronoun_policy scope="all-person-pronouns" action="forbid">
    <instruction>Final-report narrative must not use first-person, second-person, or third-person personal, possessive, or reflexive pronouns.</instruction>
  </pronoun_policy>
  <paper_ingestion_policy authority="frozen-approved-facts-only" source_metadata="forbid" invented_support="forbid">
    <instruction>Use only frozen, approved paper-derived facts. Do not add paper titles, authors, affiliations, DOI values, venues, publication details, references, or other source metadata to the final report.</instruction>
  </paper_ingestion_policy>
  <business_and_topic_summary_policy source="existing-dify-prompts" implementation="deferred">
    <instruction>When this capability is implemented later, derive company-business and topic-summary behavior from the existing Dify source prompts.</instruction>
  </business_and_topic_summary_policy>
  <runtime_model_policy add_independent_llm17_call="false" task_scope="routing-and-policy-only">
    <instruction>Do not add a separate LLM17 call, Humanizer runtime call, or Humanizer section pass under this repository contract task.</instruction>
  </runtime_model_policy>
</agent_instructions>
