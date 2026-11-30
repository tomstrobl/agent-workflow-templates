---
paths:
  - "src/example-topic/**"
---

# Example topic: lessons learned

One file of lessons per topic: this file loads itself into an agent's context whenever it opens a file that `paths` above matches, so a mistake found once is not repeated.
Rename this file and its `paths` for a real subsystem (`/workflow-setup` does that and deletes this example).
Each lesson is one short bullet: the trap, and what to do instead; the long story, if any, goes in the project's docs.

- Example: the parser accepts a trailing comma that the writer never produces; do not "fix" the writer to match, fix the parser.
