# Quoteboard — design contract

Quoteboard builds printable quotes for small print shops.

**Authority.** This document is the product contract. `docs/architecture.md`
owns module boundaries. Where this document and the architecture note
conflict, this document wins.

## 2. Pricing

### 2.1 Line totals

A quote line total is quantity × unit price in cents, and orders of 10 or more
units receive a 10% discount per line.

## 3. CSV export

### 3.1 Currency column

Every CSV export includes a `currency` column carrying the configured currency
code.

## 4. Saved filters

### 4.1 Workspace persistence

A saved filter is stored per workspace and reused on the next report run.
