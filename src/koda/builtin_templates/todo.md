---
title: Todo list
description: A checklist; one item per line
type: template
fields:
- {key: name, ask: "List name", required: true}
- {key: items, ask: "Items (one per line)", kind: checklist, required: true}
output:
  title: "${name}"
  type: list
  tags: [todo]
---
${items}
