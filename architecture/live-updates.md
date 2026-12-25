# Live updates

Two things on the page move by themselves: Genie's answer appears while it is written, and an order walks from **Placed** to **Delivered**. Both use the same simple technique, server-sent events: the browser opens one request, and the server keeps adding lines to the answer.

The difficult question is not how to send them. It is what happens when the connection breaks in the middle of an order.

## A chat turn does not belong to the page

```mermaid
flowchart LR
    send["Send message"] --> turn

    subgraph server["On the server"]
        turn(["<b>The turn</b><br/>runs on its own"])
        log["Everything that happened<br/>so far, in order"]
        saved[("Saved answer")]
        turn --> log
        turn --> saved
    end

    log -->|"steps and words"| a["Page"]
    a -. "closed or lost" .-> gone["✕"]
    log -->|"from the beginning"| b["Same page, opened again"]
    saved -->|"if it has finished"| b

    classDef key fill:#ffad65,stroke:#8a4b12,color:#1c1c1f
    class turn key
```

If a turn stopped whenever its page closed, an order could be cut off halfway. So the turn runs separately, and a page only *watches* it. Close the tab, and the turn still finishes and saves its result.

To return, the page sends the same message with the same turn number. The server recognises it. It shows the running turn from its start, or gives the saved answer. It never does the work twice.

## What travels

| Event | Meaning |
|---|---|
| `step` | A tool started, finished or was refused. This becomes the visible list of what Genie is doing |
| `text` | A few more words |
| `reset` | Forget the words so far. The model started again or said something it must not |
| `done` | The final answer. Only this one counts |
| `failed` | It did not work, and why |

Streamed words are a **draft**. This matters for one kind of sentence: "Your order is placed." A person must never read that, even for a second, if it is not true. A sentence containing words such as *order* or *placed* is therefore held back until it is complete and checked.

## Following an order

```mermaid
sequenceDiagram
    participant Page
    participant Server
    Page->>Server: follow my newest order
    Server-->>Page: PLACED
    Server-->>Page: ACCEPTED
    Note over Page: the train enters a tunnel
    Note over Server: PREPARING begins
    Page->>Server: I am back. The last thing I saw was number 1
    Server-->>Page: PREPARING
    Server-->>Page: OUT_FOR_DELIVERY
    Server-->>Page: DELIVERED, and that is all
```

Every update has a number. When the page returns, it says which number it saw last, and the server sends what is missing.

This is easy because an order's stage is calculated from the clock, not stored by a worker. The server can work out the full history at any time, so nothing has to be kept for people who were away.

## Small things that matter

- **Silence is checked.** After 15 quiet seconds the server sends a comment that the page ignores. Without it, some networks close the connection.
- **A sign-out ends the stream.** The token is checked again each time the server looks at the order.
- **A restart is polite.** Before the server stops, it ends the order streams and lets running chat turns finish and save.
- **Nothing is buffered.** The server asks proxies not to collect the words and deliver them all at once.

---

**In the code:** `LiveTurn` and `follow_order` in [`api.py`](../twiggy/api.py), the held-back sentences in `_Draft` in [`genie.py`](../twiggy/genie.py). **More:** [tracking](../docs/tracking.rst).
