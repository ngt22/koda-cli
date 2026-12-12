---
title: AI prompt
description: A structured prompt for an AI assistant
type: template
fields:
- {key: name, ask: "Prompt name", required: true}
- {key: role, ask: "Role"}
- {key: goal, ask: "Goal", required: true}
- {key: input, ask: "Input", kind: multiline}
- {key: format, ask: "Output format"}
- {key: constraints, ask: "Constraints", kind: multiline}
output:
  title: "${name}"
  type: prompt
  tags: [prompt]
---
You are ${role}.

## Goal
${goal}

## Input
${input}

## Output format
${format}

## Constraints
${constraints}
