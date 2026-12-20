# Information architecture

The screen manifest at `src/ui/manifest.json` owns screen identity, route,
navigation group, entity mapping, capability and endpoint. This table mirrors
the manifest.

| Screen | Route | Navigation group | Entity | Capability | Endpoint |
|---|---|---|---|---|---|
| Users | `/users` | Directory | User | `user:read` | `GET /api/users` |
| Projects | `/projects` | Work | Project | `project:read` | `GET /api/projects` |
