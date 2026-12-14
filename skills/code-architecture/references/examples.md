# An adapter boundary

Suppose a client reads saved orders with an `amountCents` field. New API responses carry `amountMinor` and a currency code. The contract guarantees that all old orders are in EUR. Both an order card and a receipt display the total.

| Option | What the consumer needs to know | Cost of the next change |
| --- | --- | --- |
| Parse both formats in the card and the receipt | Each view distinguishes the two schemas and supplies EUR for an old order. | A correction to the migration rule requires changing both views together. |
| Convert at each input boundary | Each input knows its source schema. Both views receive an amount in minor units and a currency. | This adds a conversion step. A new format changes the boundary that reads it. |

**Decision.** Convert both schemas to one model before passing data to the UI. Each view can still format the amount differently. Pass an old record for 1234 cents and a new response for 1234 minor units in EUR through their respective entry points. In both cases the card and the receipt should receive 1234 and EUR. Try a new JPY response as well to check that its currency survives conversion.

**What would change the decision?** If the currency of an old order is unknown, supplying EUR would misrepresent its value. Find a reliable currency source or agree on how to display an unknown currency before choosing where the conversion belongs.

## What the file tree reveals

This layout keeps the two input formats inside the orders feature.

```text
orders/
  index.ts
  money.ts
  inputs/
    saved-order.ts
    order-response.ts
  views/
    order-card.tsx
    receipt.tsx
```

Both adapters depend on the money model. The model knows neither storage keys nor response fields. The views receive a normalized amount. An external caller uses the public entry point. If changing a storage key still requires editing a view, moving the files has left the dependency in place.

## How to compare boundaries

- [David Parnas, On the Criteria To Be Used in Decomposing Systems into Modules](https://www.cs.lafayette.edu/~gexia/cs301/resources/parnas.html) compares how a change to data representation spreads through different decompositions.
- [Robert C. Martin, The Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html) distinguishes source dependencies from control flow. The number of layers depends on the system.
- [John Ousterhout, Modular Design](https://web.stanford.edu/~ouster/cgi-bin/cs190-winter18/lecture.php?topic=modularDesign) includes every constraint a caller needs to know in the cost of the interface. [Matt Pocock, codebase-design](https://github.com/mattpocock/skills/blob/main/skills/engineering/codebase-design/SKILL.md) suggests mentally removing a module and checking which details its callers would have to take over.
- [Angular style guide](https://angular.dev/style-guide#organize-your-project-by-feature-areas) illustrates grouping files by feature. Follow the project’s conventions when choosing the concrete layout.
- [Google AIP-180](https://google.aip.dev/180) illustrates compatibility risks when changing a published API. Use the actual contract to determine support obligations.
