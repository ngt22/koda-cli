---
title: Workout / practice log
description: Exercise or practice session (instrument, language, sport)
type: template
fields:
- {key: activity, ask: "Activity (an @ref links an entry, e.g. a song)", required: true}
- {key: date, ask: "Date", kind: date, default: today}
- {key: duration, ask: "Duration (min)"}
- {key: detail, ask: "Detail (distance / reps / tempo)"}
- {key: notes, ask: "Notes", kind: multiline}
output:
  title: "${activity} ${date}"
  type: workout
  tags: [workout]
  props: [activity, date, duration, detail]
---
# ${activity} (${date})

${notes}
