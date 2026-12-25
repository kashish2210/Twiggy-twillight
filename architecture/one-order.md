# The life of one order

Meet Asha, a made-up customer. She is vegetarian, allergic to peanuts, lives in Bengaluru and usually spends up to ₹500. All of that is in her profile. She types:

> something spicy under ₹300 that arrives in 30 minutes

## 1. A sentence becomes a search

The AI model turns the sentence into numbers. "Spicy" becomes a spice level of 4 or more. "Under ₹300" becomes a highest price of 299, because under 300 does not include 300.

Asha did not mention peanuts or meat this time, and the model does not need to remember them. The search tool reads her profile and removes those dishes itself.

```mermaid
sequenceDiagram
    actor Asha
    participant Genie
    participant Model as AI model
    participant Tools as MCP tools

    Asha->>Genie: something spicy under ₹300 in 30 minutes
    Genie->>Tools: view_cart
    Tools-->>Genie: the cart is empty
    Genie->>Model: the message, the cart and the list of tools
    Model-->>Genie: please search: spice 4+, up to ₹299, 30 minutes
    Genie->>Tools: search_restaurants
    Note over Tools: adds "vegetarian, no peanut"<br/>from the saved profile
    Tools-->>Genie: dishes that pass every filter
    Genie->>Model: here are the results
    Model-->>Genie: "How about…"
    Genie-->>Asha: a reply with dish cards
```

The dish cards under the reply are not written by the model. Genie looks for dish names in the reply and matches them with what the tools returned. If the model invents a dish, it gets no card and no **Add** button.

## 2. A dish enters the cart

Asha taps **Add**, or types "the first one". A tap calls the cart tool directly. A message goes through the model first. Both end at the same check:

```mermaid
flowchart TD
    ask["Add this dish"] --> one{"Same restaurant as<br/>the rest of the cart?"}
    one -->|no| r1["Refuse, and ask before<br/>switching restaurants"]
    one -->|yes| open{"Open now?"}
    open -->|no| r2["Refuse: closed"]
    open -->|yes| safe{"Fits her diet<br/>and allergens?"}
    safe -->|no| r3["Refuse, and name the rule"]
    safe -->|yes| cap{"Within a limit she<br/>set for this order?"}
    cap -->|no| r4["Refuse, and show the total"]
    cap -->|yes| save["Save the whole change"]

    classDef no fill:#5a2326,stroke:#e06c75,color:#ffffff
    classDef yes fill:#1f4d36,stroke:#5ec48b,color:#ffffff
    class r1,r2,r3,r4 no
    class save yes
```

If Asha agrees to switch restaurants, the new dishes must still satisfy the diet, allergen exclusions and spending cap she set for this order. A refused change leaves the cart exactly as it was.

Her saved ₹500 budget works differently from a limit she states. It is a habit, not a rule, so going over it brings a question and not a refusal.

## 3. She sees the real order

Genie asks for a preview. The order card shows the dishes, the total, the time and the address. **The code writes this card, not the model**, so a confused model cannot show a wrong price.

Behind the card is a *confirmation ID*. It works for five minutes, for Asha only, and only for this exact order. The model never sees it.

## 4. She says yes

Here the AI model steps aside. Genie's code reads the answer itself:

| Asha writes | What happens |
|---|---|
| "yes", "go ahead", "haan ji" | The order is placed |
| "no", "not now" | Nothing is ordered, and the cart stays |
| "yes, but make it two" | Not a clear yes. It goes to the model as a new request, and a new card follows |

Above ₹2,000 one yes is not enough. Genie asks again, with a new ID. If the total is over her budget but not above ₹2,000, Genie first asks whether the higher price is all right.

## 5. The order moves

```mermaid
stateDiagram-v2
    direction LR
    [*] --> PLACED: a clear yes
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    DELIVERED --> [*]
    PLACED --> CANCELLED: she cancels
    ACCEPTED --> CANCELLED: she cancels
    CANCELLED --> [*]
```

Each stage lasts 30 seconds in the simulator, and appears on her screen without a refresh. She can cancel until the kitchen starts. After that, the answer is an honest no.

## 6. Next week

Asha types "my usual". Genie looks up what she has ordered most often. The past only supplies the *choice of dishes*. Price, opening hours, diet and allergens are all checked again today, and she still has to say yes.

---

**In the code:** [`genie.py`](../twiggy/genie.py) runs the conversation, [`cart.py`](../twiggy/cart.py) holds the checks, [`orders.py`](../twiggy/orders.py) places the order. **Next:** [Why a yes lives in code](confirmation.md).
