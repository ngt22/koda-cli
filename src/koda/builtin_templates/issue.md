---
title: Issue
description: Bug report or issue draft
type: template
fields:
- {key: summary, ask: "Summary", required: true}
- {key: steps, ask: "Steps to reproduce", kind: multiline}
- {key: expected, ask: "Expected behavior"}
- {key: actual, ask: "Actual behavior"}
- {key: env, ask: "Environment (OS, version)"}
output:
  title: "Issue: ${summary}"
  type: issue
  tags: [issue]
---
## Summary
${summary}

## Steps to reproduce
${steps}

## Expected
${expected}

## Actual
${actual}

## Environment
${env}
