---
title: Recipe
description: Ingredients as a checklist, then steps
type: template
fields:
- {key: dish, ask: "Dish", required: true}
- {key: servings, ask: "Servings"}
- {key: time, ask: "Time"}
- {key: ingredients, ask: "Ingredients (one per line)", kind: checklist}
- {key: steps, ask: "Steps", kind: multiline}
output:
  title: "${dish}"
  type: recipe
  tags: [recipe]
  props: [servings, time]
---
## Ingredients
${ingredients}

## Steps
${steps}
