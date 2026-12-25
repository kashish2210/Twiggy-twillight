# How Twiggy Genie works

Twiggy Genie lets a person order food by talking to an AI. The talking is the easy part. The hard part is that AI models misunderstand, forget, and believe what they read, while an order costs money and a peanut can hurt someone.

One decision shapes the whole system:

> **The AI model suggests. Ordinary code decides.**

The model reads the request, picks a search and writes the reply. It never decides whether a dish is safe, whether the total is acceptable, or whether the person said yes.

## The system on one page

```mermaid
flowchart TB
    person([Person])

    subgraph clients["Where people talk"]
        web["<b>Web app</b><br/>React, dish photos, cart"]
        outside["<b>Any other AI assistant</b><br/>for example Claude Code"]
    end

    subgraph service["One Python service"]
        api["<b>HTTP API</b><br/>accounts, chat,<br/>live updates"]
        genie["<b>Genie</b><br/>runs the conversation"]
        mcp{{"<b>MCP server</b><br/>8 tools at /mcp"}}
        rules["<b>Ordering rules</b><br/>search, diet rules, cart,<br/>approval, orders"]
    end

    models["<b>AI model</b><br/>OpenRouter, Groq,<br/>Gemini or others"]
    db[("<b>Database</b><br/>PostgreSQL or SQLite")]

    person --> web
    person --> outside
    web -->|"messages"| api
    web -->|"taps on + and −"| mcp
    api --> genie
    genie <-->|"what next?"| models
    genie -->|"tool calls"| mcp
    outside -->|"tool calls"| mcp
    mcp --> rules
    rules <--> db
    api -.->|"live order status"| web

    classDef key fill:#ffad65,stroke:#8a4b12,color:#1c1c1f
    class mcp,rules key
```

Three things to notice:

1. **Every order goes through the two orange boxes.** Genie has no private shortcut to the cart. It connects to the same MCP server as a stranger's assistant, with the same kind of token. A rule written once protects both.
2. **The AI model has no line to the database.** It can only ask Genie to call a tool, and Genie may refuse.
3. **A tap is not a chat message.** The **+** button calls the cart tool directly. It is instant, uses no AI, and passes the same checks.

## What lives where

| Part | Files | Its one job |
|---|---|---|
| Web app | [`web/src`](web/src) | Show the chat, cart, approval and tracking |
| HTTP API | [`api.py`](twiggy/api.py) | Check who is calling, then stream chat and order updates |
| Accounts | [`accounts.py`](twiggy/accounts.py), [`amazon.py`](twiggy/amazon.py) | Sign-up, demo, Login with Amazon, profile, tokens |
| Genie | [`genie.py`](twiggy/genie.py), [`memory.py`](twiggy/memory.py) | Run one chat turn, read the yes, remember "my usual" |
| Models | [`model.py`](twiggy/model.py), [`relay.py`](twiggy/relay.py) | Make five different AI services look the same, and go on with the next model when one fails |
| MCP server | [`mcp_server.py`](twiggy/mcp_server.py) | Offer the eight tools with typed input and output |
| Rules | [`search.py`](twiggy/search.py), [`eligibility.py`](twiggy/eligibility.py), [`cart.py`](twiggy/cart.py), [`approval.py`](twiggy/approval.py), [`orders.py`](twiggy/orders.py) | Decide what is allowed |
| Storage | [`database.py`](twiggy/database.py), [`postgres.py`](twiggy/postgres.py), [`seed.py`](twiggy/seed.py) | Hold the tables and import the 120 restaurants and 3,000 dishes |

## The data model in short

```mermaid
flowchart LR
    R["Restaurant"] -->|"25 dishes each"| D["Dish<br/>price, spice, allergens"]
    U["User"] --> P["Profile<br/>diet, allergens, city, budget"]
    U --> C["Cart"]
    C --> D
    U --> A["Confirmation<br/>one at a time"]
    A -.->|"a fingerprint of"| C
    A ==>|"becomes, once"| O["Order<br/>a frozen copy"]
    U --> O
```

Every cart, confirmation, order and chat belongs to exactly one user. An order copies the names, prices and address at the moment of approval, so a later menu change cannot rewrite it. [The data model](architecture/data-model.md) shows every table.

## Trade-offs: choices and what they cost

| We chose | Because | The price we pay |
|---|---|---|
| Genie uses the public MCP server | One set of rules to write, test and trust | Each tool call passes through the full protocol, although it stays inside one process |
| One Python service instead of several | One thing to run, and a cart and its order share one transaction | Chat and ordering cannot grow separately |
| Code reads the yes, by exact phrases | A model can be talked into hearing a yes | "yes, but make it two" does not order. Genie treats it as a new request |
| One writer at a time in the database | Two clicks at once can never make two orders | Too slow for a large business, plenty for this one |
| Order progress is calculated from the clock | No background worker that can crash or fall behind | Only works because the orders are simulated |
| Free AI models on the public site | Anyone can try it at no cost | They are weaker and sometimes busy. The rules do not depend on them |
| Travel at 20 km/h in a straight line | The challenge gives locations but no travel speed | Delivery times are estimates that ignore roads |
| Merchant descriptions are never sent to an AI | Eight of them contain hidden instructions | An assistant cannot quote a restaurant's own description |

## What it does not do

- Orders are simulated. No restaurant is contacted and no money moves.
- There is no OAuth for MCP, so a client must be able to send a token in a header.
- Twiggy cannot control what an outside assistant says. It controls what that assistant can *do*. An outside assistant could still use a confirmation without asking its user. [Why a yes lives in code](architecture/confirmation.md) explains this limit.
- Voice ordering and group orders are not built.

## Read more

| Article | The question it answers |
|---|---|
| [The life of one order](architecture/one-order.md) | What happens between "I'm hungry" and "Delivered"? |
| [Who decides what](architecture/who-decides.md) | How does Genie choose to ask or act, and what can a fooled model do? |
| [Why a yes lives in code](architecture/confirmation.md) | Why is there a confirmation ID, and what makes it stop working? |
| [One door for every assistant](architecture/mcp-server.md) | How does the MCP server work, and what does it offer? |
| [The data model](architecture/data-model.md) | What is stored, and what is deliberately not? |
| [Live updates](architecture/live-updates.md) | How do words and order stages appear, and survive a lost connection? |
| [Where it runs](architecture/deployment.md) | What is on AWS, and what can reach what? |
