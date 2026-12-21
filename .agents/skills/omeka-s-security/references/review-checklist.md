# Review checklist

- [ ] Every controller/action that changes state is registered, ACL-checked, and uses a CSRF-protected form.
- [ ] API adapters validate input in `validateRequest`/`hydrate` and rely on ACL assertions for ownership and visibility; private resources are not exposed through custom endpoints.
- [ ] Custom queries use bound parameters; no string-built SQL/DQL.
- [ ] Every `.phtml` output uses the correct escaper; rich text is limited to trusted editors.
- [ ] Uploads end in `Omeka\File\Validator` (media ingesters and the asset adapter call it; a module storing a file itself must); remote fetches validate scheme/host.
- [ ] No secrets in the repository, Blueprints, logs, or release ZIP.
- [ ] Jobs and CLI commands check permissions or are only reachable by authorised users.
- [ ] Release archive excludes `.git`, tests, `.env`, local config.
- [ ] Dependencies (`composer.lock`, `package-lock.json`) are current and from trusted sources.
- [ ] Documented how to report vulnerabilities (SECURITY.md).
