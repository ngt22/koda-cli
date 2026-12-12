---
title: docker compose service
description: One service block for compose.yaml
type: template
fields:
- {key: name, ask: "Service name", required: true}
- {key: image, ask: "Image", required: true}
- {key: ports, ask: "Ports (host:container)"}
- {key: volumes, ask: "Volume (host:container)"}
- {key: restart, ask: "Restart", kind: choice, choices: ["no", always, on-failure, unless-stopped], default: unless-stopped}
output:
  title: "compose ${name}"
  tags: [docker]
---
  ${name}:
    image: ${image}
    restart: ${restart}
    ports: ["${ports}"]
    volumes: ["${volumes}"]
