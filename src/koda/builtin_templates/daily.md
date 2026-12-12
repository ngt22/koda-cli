---
title: Daily report
description: What was done, what is next, blockers
type: template
fields:
- {key: done, ask: "Done", kind: multiline, required: true}
- {key: next, ask: "Next", kind: multiline}
- {key: blockers, ask: "Blockers", kind: multiline}
output:
  title: "Daily ${_date}"
  type: report
  tags: [daily]
---
# Daily ${_date}

## Done
${done}

## Next
${next}

## Blockers
${blockers}
