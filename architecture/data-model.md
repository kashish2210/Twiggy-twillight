# The data model

Fourteen tables hold everything. They fall into three groups with different lives: a menu that rarely changes, things that belong to a person, and orders that must never change.

**The menu and the cart.** A cart only points at dishes. It copies nothing.

```mermaid
erDiagram
    direction LR
    restaurants ||--|{ dishes : "serves"
    dishes ||--o{ cart_items : "is chosen in"
    carts ||--o{ cart_items : "contains"

    restaurants {
        text id PK
        text name
        text city
        int is_open
        text description "never sent to an AI"
    }
    dishes {
        text id PK
        text restaurant_id FK
        text veg_type
        int spice_level "0 to 5"
        json allergens "required"
        int price "rupees"
    }
    cart_items {
        int user_id PK
        text dish_id PK
        int quantity "1 to 50"
    }
    carts {
        int user_id PK
        json diets "limits from the chat"
        json allergens
        int max_total
        int revision "grows with each edit"
    }
```

**A person and their orders.** Everything here belongs to exactly one user.

```mermaid
erDiagram
    direction LR
    users ||--|| profiles : "has"
    users ||--o{ access_tokens : "signs in with"
    users ||--o| carts : "fills"
    users ||--o| confirmations : "is asked with"
    users ||--o{ orders : "places"
    users ||--o| chats : "talks in"

    users {
        int id PK
        text email "may be empty"
        text password_hash
    }
    profiles {
        int user_id PK
        text diet
        json allergens
        text address
        int budget
    }
    access_tokens {
        text token_hash PK
        real expires_at "seven days"
    }
    confirmations {
        int user_id PK
        text id_hash
        text offer_hash "fingerprint"
        real expires_at "five minutes"
    }
    orders {
        text id PK
        text id_hash "used only once"
        real placed_at
        real cancelled_at
        json facts "a frozen copy"
    }
```

Demo users and people who sign in with Amazon have no email. The pictures show the important columns only. Four small helper tables are left out: `demo_users` counts the free messages, `amazon_users` links a Login with Amazon, `chat_days` counts daily messages, and `login_attempts` slows down password guessing.

## Six choices worth explaining

**Allergens live inside the dish.** In a separate table, a failed import could leave a dish without its allergens, and it would look safe. In one row, a dish and its warnings arrive together or not at all.

**A cart stores no prices.** It holds dish IDs and quantities, and prices are read fresh each time. A cart can therefore never show an old price.

**An order stores everything.** It is the opposite of a cart: a frozen copy of the names, prices and address that the person approved. If a dish becomes more expensive tomorrow, yesterday's order still shows what was agreed.

**A person has at most one confirmation.** The user *is* the key of the table. A new preview replaces the old one, so two valid approvals can never exist side by side.

**An order has no status column.** Its stage is calculated from when it was placed and how long a stage lasts. There is no background job, so a restart cannot skip or lose a stage. The only thing ever written later is a cancellation.

**The database checks, too.** A price must be above zero, a quantity between 1 and 50, and a Jain-friendly dish must be vegetarian. The code checks these first. The database is the second lock.

## What is never stored

| Secret | What is stored instead |
|---|---|
| Password | A slow scrypt hash |
| Sign-in token | A SHA-256 hash |
| Confirmation ID | A SHA-256 hash |
| Name and email from Amazon | Nothing. Only Amazon's ID for this app |

## Two databases, one set of rules

On a laptop, a SQLite file needs no installation. The public site uses PostgreSQL. The code is written once, and a thin layer in [`postgres.py`](../twiggy/postgres.py) makes PostgreSQL behave the same way, including **one writer at a time**. The tests can run against both.

One writer at a time means that reading a cart, checking it and saving an order cannot be interrupted by another change. It limits how many orders per second are possible, which is the right trade for this project and the first thing to revisit for a large one.

---

**In the code:** every table is in the `SCHEMA` text at the top of [`database.py`](../twiggy/database.py).
