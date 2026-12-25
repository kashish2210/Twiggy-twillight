# Where it runs

Twiggy is deployed in two separate pieces. The manual is a folder of finished pages. The app is a small server. Neither needs the other, so a mistake in the manual cannot stop an order.

| Piece | Address | Runs on |
|---|---|---|
| App and MCP server | <https://15-207-133-118.sslip.io> | Amazon Lightsail in Mumbai, 2 GB |
| Manual | <https://twiggy-docs.amplify.app/> | AWS Amplify |

```mermaid
flowchart TB
    visitor([Browser])
    assistant([AI assistant])
    git["GitHub<br/>main branch"]

    subgraph amplify["AWS Amplify"]
        docs["Manual<br/>finished pages"]
    end

    subgraph lightsail["One Lightsail server · Docker Compose"]
        subgraph outer["Can reach the internet"]
            caddy["<b>web</b> · Caddy<br/>HTTPS, web page, photos"]
            api["<b>api</b> · Python<br/>chat, tools, rules"]
        end
        subgraph inner["Closed network"]
            db[("<b>db</b><br/>PostgreSQL")]
            seed["<b>seed</b><br/>loads the menu, then stops"]
        end
    end

    ai["Free AI models<br/>OpenRouter · Groq · Gemini"]

    visitor -->|"HTTPS"| caddy
    assistant -->|"HTTPS /mcp"| caddy
    visitor --> docs
    caddy -->|"/api and /mcp"| api
    api --> db
    seed --> db
    api -->|"HTTPS"| ai
    git -->|"every push"| docs

    classDef key fill:#ffad65,stroke:#8a4b12,color:#1c1c1f
    class caddy key
```

Only the orange box is open to the world. The database has no public port and sits on a network without internet access. Its password is generated on the server and never leaves it.

## Why this shape

**One address for everything.** Caddy serves the web page and passes `/api` and `/mcp` on to Python. The browser sees one site, so it needs no exceptions for talking to another one.

**HTTPS without buying a domain.** The free service sslip.io turns `15-207-133-118.sslip.io` into the address 15.207.133.118. Caddy then gets a certificate and renews it by itself.

**A plain server, not serverless.** Genie holds connections open while it thinks and while an order is tracked. A small server does that naturally, and it costs the same every month: $12 at the prices of December 2026. The free AI models stop at their limits instead of sending a bill.

**Containers with few rights.** The web page and the API run on read-only file systems with almost no system rights. A break-in would find little to change.

## Protecting a public chat

Strangers can use the site, and AI services have daily limits. So the server counts:

| Limit | Default with free models |
|---|---|
| Messages in a demo before sign-up | 3 |
| Messages for one user in a day | 20 |
| Messages for everyone in a day | 100 |

When one AI model reaches its limit or fails, Genie goes on with the next one in the middle of the same answer. The models are listed from best to worst. Only when none is left does it say so. Buttons, carts, approvals and tracking keep working, because they need no AI.

## On your own computer

```console
docker compose up --build --wait
```

Nearly the same containers run locally, with a SQLite file instead of PostgreSQL. The app is on port 8861 and the manual on port 8860, reachable only from your computer.

## What could be better

- **One server is one point of failure.** If it stops, the app stops. A second one would need a load balancer, and running chats, which now live in memory, would need a shared home.
- **The app is updated by hand**, with two commands. The manual updates itself.
- **Backups are server snapshots** that someone has to take.

---

**In the code:** [`deploy/`](../deploy) and [`web/Caddyfile`](../web/Caddyfile). **More:** [the deployment guide](../docs/deploy.rst), step by step.
