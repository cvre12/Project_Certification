# Fictional name candidates

Generate fictional English first-name and last-name pairs for a project team.
Names must be ordinary but not famous, not copied from examples, and not
similar to names already selected for this task.

Forbidden Dify/example first names:

- Alex
- Chris
- Jane
- John
- Michael
- Sarah

Example full names that must not be reused:

- Avery North
- Jordan Blake
- Taylor Quinn

The runtime will also reject:

- duplicate first names in the same current team;
- duplicate last names in the same current team;
- exact duplicate full names after case-folded normalization;
- highly similar spellings by RapidFuzz ratio at the configured threshold;
- names already reserved or committed in the SQLite name repository.
