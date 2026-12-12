---
title: systemd service unit
description: A .service unit file
type: template
fields:
- {key: name, ask: "Service name", required: true}
- {key: summary, ask: "Description", required: true}
- {key: exec, ask: "ExecStart (absolute path and args)", required: true}
- {key: user, ask: "User (blank for root)"}
- {key: workdir, ask: "WorkingDirectory"}
- {key: restart, ask: "Restart", kind: choice, choices: ["no", on-failure, always], default: on-failure}
output:
  title: "${name}.service"
  tags: [systemd]
---
[Unit]
Description=${summary}
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=${exec}
User=${user}
WorkingDirectory=${workdir}
Restart=${restart}

[Install]
WantedBy=multi-user.target
