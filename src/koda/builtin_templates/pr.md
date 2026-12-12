---
title: Pull request
description: Pull request description
type: template
fields:
- {key: summary, ask: "Summary", required: true}
- {key: changes, ask: "Changes", kind: multiline}
- {key: why, ask: "Why"}
- {key: testing, ask: "Testing"}
output:
  title: "PR: ${summary}"
  type: pr
  tags: [pr]
---
## Summary
${summary}

## Changes
${changes}

## Why
${why}

## Testing
${testing}
