---
title: Movie
description: Movie log with rating
type: template
fields:
- {key: title, ask: "Title", required: true}
- {key: director, ask: "Director"}
- {key: year, ask: "Year"}
- {key: watched, ask: "Watched on", kind: date, default: today}
- {key: rating, ask: "Rating", kind: choice, choices: ["1", "2", "3", "4", "5"]}
- {key: notes, ask: "Notes", kind: multiline}
output:
  title: "${title}"
  type: movie
  tags: [movie]
  props: [director, year, watched, rating]
---
# ${title}

${notes}
