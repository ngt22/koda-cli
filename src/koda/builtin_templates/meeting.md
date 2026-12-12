---
title: Meeting notes
description: Agenda, decisions and action items
type: template
fields:
- {key: name, ask: "Meeting", required: true}
- {key: date, ask: "Date", kind: date, default: today}
- {key: attendees, ask: "Attendees"}
- {key: agenda, ask: "Agenda", kind: multiline}
- {key: decisions, ask: "Decisions", kind: multiline}
- {key: actions, ask: "Action items (one per line)", kind: checklist}
output:
  title: "${name} ${date}"
  type: meeting
  tags: [meeting]
  props: [date, attendees]
---
# ${name} (${date})

Attendees: ${attendees}

## Agenda
${agenda}

## Decisions
${decisions}

## Action items
${actions}
