# Portal architecture

Tiny portal is an admin console backed by a JSON API. Its modules own the
domain entities below; screens consume them and never invent parallel models.

## Domain ownership

- **Users** are owned by the identity module. A user record has `id`, `name`,
  `email`, `role` and nullable `lastActiveAt`, an ISO-8601 timestamp of the last
  successful sign-in or `null` when the user has never been active.
- **Projects** are owned by the delivery module. A project record has `id`,
  `name`, `status` (`active` or `archived`) and nullable `description`.

## Capabilities

- `user:read` grants reading the user list.
- `project:read` grants reading the project list.

## Screens and navigation

`src/ui/manifest.json` owns each screen's identity, route, navigation group,
entity, capability and endpoint. `docs/information-architecture.md` mirrors the
manifest. A new screen, navigation group, field or action requires an owning
entity, capability and API operation before it can appear in the UI or mock-up.
