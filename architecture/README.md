# Architecture articles

Start with [How Twiggy Genie works](../ARCHITECTURE.md) for the whole system on one page. Each article here takes one question further and can be read alone, in about five minutes.

```mermaid
mindmap
  root((Twiggy Genie))
    Ordering
      The life of one order
      Why a yes lives in code
    Safety
      Who decides what
    Connections
      One door for every assistant
      Live updates
    Foundations
      The data model
      Where it runs
```

| If you want to know… | Read |
|---|---|
| what happens between "I'm hungry" and "Delivered" | [The life of one order](one-order.md) |
| what stops an AI from doing something stupid | [Who decides what](who-decides.md) |
| how one yes can never become two orders | [Why a yes lives in code](confirmation.md) |
| how to connect your own assistant | [One door for every assistant](mcp-server.md) |
| what is stored about a person | [The data model](data-model.md) |
| what happens if the page is closed halfway | [Live updates](live-updates.md) |
| what runs on AWS and what it costs | [Where it runs](deployment.md) |

These articles explain why. The [manual](https://twiggy-docs.amplify.app/) explains how to use each part.
