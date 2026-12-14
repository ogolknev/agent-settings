# Decisions about simplicity

## Extract a rule

Consider this part of a checkout.

```ts
const shipping = order.isPickup || order.subtotalCents >= freeShippingThresholdCents
  ? 0
  : deliveryFeeCents
await charge(order.subtotalCents + shipping)
```

If the checkout also handles discounts and taxes, a reader has to switch from following the payment steps to interpreting delivery policy. Keeping the same inputs in scope, the call can read as follows.

```ts
const shipping = shippingCostCents(order)
await charge(order.subtotalCents + shipping)
```

The caller can now treat the delivery policy as a single step. Check pickup, delivery just below the threshold, and the threshold itself. A helper that just returns `order.subtotalCents` would add a lookup without clarifying this calculation.

## Keep an important ordering constraint

Suppose a handler returns the saved result for a completed request and rejects expired requests that have no result. Turning nested branches into guard clauses can simplify the flow. Checking expiry first would change the answer for a completed request that has since expired. Test that overlap before choosing the order.

## Decide what to share

A preview and a receipt both format amounts. If they share a rounding rule, centralize that rule. A preview may still say “about” while a receipt shows the exact amount. If a single formatter now needs flags for the screen, layout, and wording, let each caller compose its own message around the shared calculation.

## Sources

- [Robert C. Martin, Clean Code, First Principles](https://www.informit.com/articles/article.aspx?p=3222335) illustrates how extraction and top-down ordering can reveal the main operation.
- [Martin Fowler, Extract Function](https://refactoring.com/catalog/extractFunction.html) and [Inline Function](https://refactoring.com/catalog/inlineFunction.html) illustrate both directions of the same decision.
- [Kent Beck’s simple design rules, described by Martin Fowler](https://martinfowler.com/bliki/BeckDesignRules.html) balance working behavior, intent, duplication, and the number of moving parts.
- [Sandi Metz, The Wrong Abstraction](https://sandimetz.com/blog/2016/1/20/the-wrong-abstraction) shows how a shared implementation can grow unrelated branches as its callers diverge.
- [Google’s review guide](https://google.github.io/eng-practices/review/reviewer/looking-for.html) and [Anthropic’s code-simplifier](https://github.com/anthropics/claude-plugins-official/blob/main/plugins/code-simplifier/agents/code-simplifier.md) discuss unnecessary generalization, readability, and preserving behavior.
