---
title: SSH host
description: One Host block for ~/.ssh/config
type: template
fields:
- {key: host, ask: "Host alias", required: true}
- {key: hostname, ask: "HostName (IP or domain)", required: true}
- {key: user, ask: "User"}
- {key: port, ask: "Port", default: "22"}
- {key: identity, ask: "IdentityFile", default: "~/.ssh/id_ed25519"}
- {key: jump, ask: "ProxyJump (blank for none)"}
output:
  title: "ssh ${host}"
  shortcut: "ssh-${host}"
  tags: [ssh]
---
Host ${host}
    HostName ${hostname}
    User ${user}
    Port ${port}
    IdentityFile ${identity}
    ProxyJump ${jump}
