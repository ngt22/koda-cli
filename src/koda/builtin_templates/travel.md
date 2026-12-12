---
title: Travel plan
description: Itinerary for a trip
type: template
fields:
- {key: destination, ask: "Destination", required: true}
- {key: dates, ask: "Dates", required: true}
- {key: transport, ask: "Transport"}
- {key: stay, ask: "Stay"}
- {key: notes, ask: "Notes", kind: multiline}
output:
  title: "Trip: ${destination} ${dates}"
  type: travel
  tags: [travel]
  props: [destination, dates]
---
# ${destination} (${dates})

- Transport: ${transport}
- Stay: ${stay}

${notes}
