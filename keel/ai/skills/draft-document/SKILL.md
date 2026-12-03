---
name: draft-document
description: >
  Draft a new document in program/ (a policy, standard, process, gap,
  exception, risk or any other type) so that it is valid and connected to
  what already exists. Use when asked to write, add or draft a document.
allowed-tools: Bash(kilagen:*), Read, Write, Edit, Glob, Grep
---

# Draft a document

1. Run `kilagen build`, then read `_site/registry.json`: what exists, the vocabularies, the framework coverage.
2. Run `kilagen new <type> <slug>`. It writes the template in the right folder; fill that file, never create one by hand.
3. Run `kilagen check` and fix every error. Review warnings are information.
4. Report what was written, what was left as `REPLACE ME`, and which documents it links to.

## What `check` cannot catch

- **Never invent a fact.** An unknown date, owner, approver or severity stays `REPLACE ME` and is listed in the report. A blank can be filled; a guess cannot be seen.
- **Never invent a framework mapping.** Map a requirement to a clause only when the source or the user says so.
- **Never add a vocabulary entry to make a document validate.** If the value is missing from `program/model/`, ask.
- **A clause with a title and a text of its own is one entry with both `title` and `text`.** Never write the title in bold inside the text.
- **A requirement is one enforceable statement.** Context goes in the body, and the body never copies or indexes the requirements: the dashboard draws them after it.
- **Evidence is an id from `program/model/evidence.yml`, never a committed file.** If the proof is not in the catalog yet, propose the entry.
