---
title: cron job
description: One crontab line
type: template
fields:
- {key: schedule, ask: "Schedule (m h dom mon dow)", required: true, default: "0 3 * * *"}
- {key: command, ask: "Command", required: true}
- {key: comment, ask: "Comment"}
output:
  title: "cron ${comment}"
  tags: [cron]
---
# ${comment}
${schedule} ${command}
