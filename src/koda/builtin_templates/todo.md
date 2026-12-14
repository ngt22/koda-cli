---
title: Todo
description: One todo per entry; mark done with `koda tag <ref> done`
type: template
fields:
- {key: item, ask: "Todo", required: true}
- {key: due, ask: "Due date (YYYY-MM-DD or 'today')", kind: date}
output:
  title: "${item}"
  type: todo
  tags: [todo]
  props: [due]
---
${item}
