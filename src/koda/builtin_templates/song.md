---
title: Song
description: Song metadata and lyrics
type: template
fields:
- {key: title, ask: "Title", required: true}
- {key: artist, ask: "Artist", required: true}
- {key: album, ask: "Album"}
- {key: released, ask: "Release date", kind: date}
- {key: length, ask: "Length (m:ss)"}
- {key: lyrics, ask: "Lyrics", kind: multiline}
output:
  title: "${artist} - ${title}"
  type: song
  tags: [music]
  props: [artist, album, released, length]
---
# ${artist} - ${title}

${lyrics}
