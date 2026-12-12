---
title: Journal
description: Diary or weekly review
type: template
fields:
- {key: highlights, ask: "Highlights", kind: multiline, required: true}
- {key: lessons, ask: "Lessons", kind: multiline}
- {key: next, ask: "Next", kind: multiline}
output:
  title: "Journal ${_date}"
  type: journal
  tags: [journal]
---
# ${_date}

## Highlights
${highlights}

## Lessons
${lessons}

## Next
${next}
