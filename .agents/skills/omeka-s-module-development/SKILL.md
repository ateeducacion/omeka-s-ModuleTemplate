---
description: Develop, extend, debug, and package Omeka S modules (PHP, Laminas, Doctrine), including Module.php and AbstractModule, config/module.ini, module.config.php, service factories, event listeners, API adapters, entities, forms, controllers, routes, jobs, and the install/upgrade lifecycle. Use when creating or changing code inside an Omeka S module. Not for Omeka Classic plugins, theme templates, or WordPress and Moodle plugins.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-module-development
    github-ref: refs/tags/v1.0.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: bed92e21a877c24343aef790c252bd0770522164
    version: 1.0.1
name: omeka-s-module-development
---
# Omeka S module development

Workflow for creating or changing an Omeka S module without touching core.

## When to use

Any change to a directory that contains `config/module.ini` and `Module.php`: new features, hooks into core screens or the API, new database tables, settings pages, admin routes, upgrades, bug fixes.

## 1. Inspect first

1. Read `config/module.ini`: `name`, `version`, `omeka_version_constraint`, `configurable`.
2. Read `Module.php`, `config/module.config.php`, `composer.json` (PHP floor, dev tools) and the existing `test/` setup.
3. Find the target Omeka S version (`omeka-s-cli core:version`, or core `application/Module.php`). Core 4.0 and 4.1 need PHP >= 7.4, 4.2 needs >= 8.1 and 4.3 needs >= 8.2 (`composer.json`, `Omeka\Stdlib\Environment::PHP_MINIMUM_VERSION`); a module may support older PHP only if its own `composer.json` says so. Match the module's existing PHP floor and code style rather than imposing one.
4. Look at a similar core class or an existing module before inventing a pattern. Core source is the ground truth: `application/src/Module/AbstractModule.php`, `application/config/module.config.php`.

## 2. Module anatomy

```text
MyModule/
├── config/module.ini            required: [info] name, version
├── config/module.config.php     returned by Module::getConfig()
├── Module.php                   class Module extends \Omeka\Module\AbstractModule
├── src/                         PSR-4 namespace = module directory name (default autoloader)
├── view/                        .phtml templates (add via view_manager.template_path_stack)
├── asset/  language/  data/     optional
└── test/                        optional
```

`AbstractModule::getAutoloaderConfig()` registers `src/` under the module's namespace, so the directory name and PHP namespace must match. A copy-ready skeleton is in [assets/module-skeleton](assets/module-skeleton).

Omeka S refuses a module whose `module.ini` lacks `name` or `version` (state `invalid_ini`). Other recognised keys seen in official and community modules: `description`, `author`, `author_link`, `module_link`, `support_link`, `license`, `tags`, `configurable`, `omeka_version_constraint` (Composer-style constraint, e.g. `^4.0.0`), `translation_directory`.

## 3. Lifecycle hooks (override on `Module`)

| Method | Use |
|---|---|
| `install(ServiceLocatorInterface $services)` | Create tables (`$services->get('Omeka\Connection')->executeStatement(...)`), seed settings. Throw to abort install. |
| `uninstall($services)` | Remove only what this module created. |
| `upgrade($oldVersion, $newVersion, $services)` | Run when `module.ini` `version` is higher than the stored one. Compare with `version_compare`; make each step idempotent. |
| `onBootstrap(MvcEvent $e)` | Call `parent::onBootstrap($e)` first (it sets the service locator and calls `attachListeners`). |
| `attachListeners($sharedEventManager)` | Attach event listeners (see [events](references/events-and-config.md)). |
| `getConfigForm($renderer)` / `handleConfigForm($controller)` | Settings screen; needs `configurable = true` in `module.ini`. |
| `getConfig()` | `return include __DIR__ . '/config/module.config.php';` |

## 4. Choose the extension point

| Need | Mechanism |
|---|---|
| Change core behaviour or output | Shared event listener in `attachListeners()` |
| New admin/site page | Controller + `router.routes` + `navigation` + `view_manager` |
| New persistent data | Doctrine entity in `src/Entity` + `entity_manager.mapping_classes_paths`; API adapter + representation if exposed via REST |
| Filter API results | `api.search.query` on the relevant adapter |
| Settings | `Omeka\Settings` (global), `Omeka\Settings\Site`, `Omeka\Settings\User` services |
| Background work | A job class extending `Omeka\Job\AbstractJob`, dispatched with `Omeka\Job\Dispatcher` |
| Permissions | ACL rules on `Omeka\Acl` (see `omeka-s-security`) |
| Custom view helper, form element, controller plugin, block layout, data type | Matching key in `module.config.php` with a factory |

Prefer factories over `new` with service lookups inside constructors; register them under the config key for that component type (list in [events-and-config](references/events-and-config.md)).

## 5. Decision rules

- Never edit `application/`. If an event or config key does not exist for your need, say so; do not invent one.
- Check the exact event name and payload in the target version's source (`grep -rn "triggerEvent\|->trigger(" application/src application/view`) before attaching.
- Use API calls (`$this->api()` in controllers, `$services->get('Omeka\ApiManager')`) instead of raw SQL for core data; they apply permissions and fire events.
- Settings keys are global strings: prefix them with the module name.
- Keep `module.ini` `version` and the git tag / release ZIP version in sync.

## 6. Common mistakes

- Namespace not matching the directory name, so classes are not autoloaded.
- Writing `install()` SQL that fails on re-install because `uninstall()` left tables behind (or vice versa).
- Trusting UI visibility as authorization: hiding a link is not access control.
- Using `$_GET`/`$_POST` directly or echoing values without escaping (see `omeka-s-security`).
- Changing the Doctrine entity without a matching `upgrade()` migration.
- Shipping `vendor/` dev dependencies or tests in the release ZIP.

## 7. Verify

```bash
php -l Module.php && find src -name '*.php' -print0 | xargs -0 -n1 php -l
# Inside a running installation: activate and exercise the module
omeka-s-cli module:install MyModule        # Omeka-S-Cli, if available
omeka-s-cli module:status MyModule
```

Then run the module's PHPUnit and lint targets (see `omeka-s-testing`). In the admin UI, install, open the config form, deactivate, upgrade by bumping the version, and uninstall. Report which of these you actually ran.

## References

- [events-and-config.md](references/events-and-config.md): config keys, verified event names, ACL and entity notes.
- Official docs: <https://omeka.org/s/docs/developer/> (events: `events/server_event_reference`, services: `configuration/services_and_factories`); core source: <https://github.com/omeka/omeka-s>; example modules: <https://github.com/omeka-s-modules>.
