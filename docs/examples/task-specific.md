# Builder (bad example: written for one job)

## Owns
Implementing POST /items/{sku}/reserve and the `reservation_id` field.

## Picks up work
Messages from the planner.

## Passes work on
Returns HTTP 409 when stock is short, and tells the checker.

## Says no when
- The fastest, best and cleanest fix is not obvious.
