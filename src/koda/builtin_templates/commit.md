---
title: Commit message
description: Conventional Commits message
type: template
fields:
- {key: kind, ask: "Type", kind: choice, choices: [feat, fix, docs, refactor, test, chore, perf, build, ci], required: true}
- {key: scope, ask: "Scope in parentheses, e.g. (cli); blank for none"}
- {key: subject, ask: "Subject", required: true}
- {key: body, ask: "Body", kind: multiline}
output:
  title: "${kind}: ${subject}"
  type: commit
  tags: [commit]
---
${kind}${scope}: ${subject}

${body}
