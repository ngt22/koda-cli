---
title: Book
description: Reading log with rating
type: template
fields:
- {key: title, ask: "Title", required: true}
- {key: author, ask: "Author"}
- {key: published, ask: "Published"}
- {key: finished, ask: "Finished on", kind: date, default: today}
- {key: rating, ask: "Rating", kind: choice, choices: ["1", "2", "3", "4", "5"]}
- {key: notes, ask: "Notes", kind: multiline}
output:
  title: "${title}"
  type: book
  tags: [book]
  props: [author, published, finished, rating]
---
# ${title}

${notes}
