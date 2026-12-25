# Why a yes lives in code

Suppose an assistant shows you a ₹240 order and you say yes. Between the card and your yes, the price rises to ₹480. Or your connection drops, and the app sends your yes twice. Or the assistant simply decides that you said yes.

A sentence in a prompt, such as "always ask before ordering", solves none of these. A small piece of data does.

## A receipt for what you saw

`preview_order` returns the exact order together with a **confirmation ID**. The database stores a fingerprint of everything on the card: dishes, quantities, prices, address and the version of the cart. `place_order` accepts nothing but that ID, and compares the fingerprint again.

```mermaid
flowchart TD
    id["place_order is called<br/>with a confirmation ID"] --> used{"Did this ID already<br/>place an order?"}
    used -->|yes| same["Return that same order.<br/>Nothing new is ordered"]
    used -->|no| known{"Is it this user's<br/>current ID?"}
    known -->|no| refuse["Refuse.<br/>Preview again"]
    known -->|yes| time{"Younger than<br/>five minutes?"}
    time -->|no| refuse
    time -->|yes| match{"Is the order still<br/>exactly the same?"}
    match -->|no| refuse
    match -->|yes| big{"Above ₹2,000, and<br/>the first yes?"}
    big -->|yes| again["Order nothing. Return a<br/>second ID and ask again"]
    big -->|no| place["Save the order and empty<br/>the cart, in one step"]

    classDef no fill:#5a2326,stroke:#e06c75,color:#ffffff
    classDef yes fill:#1f4d36,stroke:#5ec48b,color:#ffffff
    classDef wait fill:#ffad65,stroke:#8a4b12,color:#1c1c1f
    class refuse no
    class place,same yes
    class again wait
```

## What makes an ID stop working

- Five minutes have passed.
- The cart was edited, **even if the edit was undone**. Two changes that cancel out still mean that the person looked away from the card.
- A price changed, or the restaurant closed.
- The profile was saved again, for example with a new address or allergen.
- A newer preview replaced it.
- Somebody else tries to use it.

## Pressing the button twice

A lost connection is the classic way to pay for two dinners. The app does not know whether its request arrived, so it sends it again.

```mermaid
sequenceDiagram
    participant App
    participant Twiggy
    participant DB as Database

    App->>Twiggy: place_order (ID 7Kx…)
    Twiggy->>DB: save the order, empty the cart
    Twiggy--xApp: the answer is lost
    Note over App: Did it work? No idea.
    App->>Twiggy: place_order (ID 7Kx…) again
    Twiggy->>DB: has this ID ordered before?
    DB-->>Twiggy: yes, here it is
    Twiggy-->>App: the same order, not a second one
```

Repeating is therefore always safe, today or next month. This is tested with ten simultaneous requests for the same ID, which create one order.

The database lets one writer in at a time. The check, the saved order and the emptied cart share one transaction, so either all three happen or none do.

## What an ID cannot prove

An ID proves that *this order* was shown to *this account* and is still correct. **It cannot prove that a human said yes.**

In Genie we close that gap. The model never receives the ID, and Genie's own code reads the person's answer.

An outside assistant does receive the ID, because it has to send it back. We tell it to stop and wait for a yes, and we mark the tool as one that changes things, so that a client can ask its user first. We cannot force it. That is an honest limit of any tool server, and the reason why orders above ₹2,000 need two separate calls.

The database keeps only a hash of each ID. Somebody who copies the database cannot use one.

---

**In the code:** [`approval.py`](../twiggy/approval.py) issues and checks the ID, [`orders.py`](../twiggy/orders.py) spends it. **More:** [the approval guide](../docs/approval.rst).
