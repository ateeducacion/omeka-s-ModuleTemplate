# Module configuration keys, events, ACL

Verified against Omeka S v4.2.1 core source (`application/config/module.config.php`, `application/src`) and re-checked against v4.3.0: the event names below are unchanged. Re-check when targeting another version.

## Top-level keys of `module.config.php`

Keys present in core's `application/config/*.config.php` and used by modules:

| Key | Purpose |
|---|---|
| `view_manager.template_path_stack` | Directories searched for `.phtml` templates |
| `controllers` (`factories`/`invokables`) | Controllers; every registered controller becomes an ACL resource |
| `controller_plugins` | `$this->myPlugin()` in controllers |
| `view_helpers` | `$this->myHelper()` in templates |
| `form_elements` | Laminas form elements and forms |
| `service_manager` | Generic services and factories |
| `api_adapters.invokables` | Map of API resource name to adapter class; adapters are ACL resources |
| `entity_manager.mapping_classes_paths`, `entity_manager.proxy_paths` | Doctrine entity directories and proxy cache |
| `router.routes` | Laminas router; admin routes nest under `admin` → `child_routes`, site routes under `site` |
| `navigation` (`AdminModule`, `AdminGlobal`, `site`, ...) | Admin and site navigation entries; each page can carry `resource` for ACL |
| `translator.translation_file_patterns` | gettext `.mo` files |
| `block_layouts`, `data_types`, `media_ingesters`, `media_renderers`, `file_renderers` | Extend page blocks, value data types, media handling |
| `permissions.acl_resources` | Extra ACL resource ids (read by `Omeka\Service\AclFactory`) |
| `js_translate_strings` | Strings exposed to JavaScript |
| `captchas.factories` | 4.3.0+: CAPTCHA providers for `Omeka\CaptchaManager` (core registers `recaptcha_v2`, `recaptcha_v3`, `hcaptcha`, `turnstile`) |

Module-specific settings defaults are conventionally stored under a key named after the module (for example `'MyModule' => ['settings' => [...]]`); this is a community convention, not an Omeka requirement.

## Doctrine entities

```php
// config/module.config.php
return [
    'entity_manager' => [
        'mapping_classes_paths' => [dirname(__DIR__) . '/src/Entity'],
        'proxy_paths' => [dirname(__DIR__) . '/data/doctrine-proxies'],
    ],
];
```

Core 4.2 and 4.3 require `doctrine/orm ^2.11` and `doctrine/dbal ^2.13` (core `composer.json`). Create tables in `install()`; the schema is not generated automatically.

For raw SQL through `Omeka\Connection`, use the DBAL 2.13 methods that survive DBAL 3: `executeStatement()` for writes, `executeQuery()` and `fetchAssociative()` / `fetchAllAssociative()` for reads. Core 4.3.0 replaced most of its own `query()`, `fetch()` and `execute()` calls with these.

## Changes in 4.3.0 that touch modules

- PHP >= 8.2 (`composer.json` platform and `Environment::PHP_MINIMUM_VERSION`); the core CI matrix is 8.2 to 8.6.
- Core factories now type-hint `Psr\Container\ContainerInterface`; no core file uses `Interop\Container\ContainerInterface` any more. The `Interop` name is now only an alias that laminas-servicemanager creates (core commit `a3865a1e`), so existing factories keep working; type-hint the PSR interface in new ones, as core does.
- New services: `Omeka\HttpClientNoPrivate` (non-shared; refuses private and reserved IP ranges, for URLs from untrusted sources) and `Omeka\CaptchaManager`. New view helpers `formOmekaCaptcha` and `formRepeatable`; new form element `Omeka\Form\Element\Captcha`.
- ACL: a new `can-assign-items` privilege on `Omeka\Entity\ItemSet`, allowed when the user owns the item set or it is open (`global_admin` and `site_admin` have it on every item set). `ItemAdapter::hydrate()` silently skips any newly assigned item set that fails the check, so code that assigns item sets through the API manager as an `editor` or lower now loses closed item sets owned by others, with no error. A module whose roles inherit from `editor` (or lower) and must keep the 4.2 behaviour has to allow `can-assign-items` on `Omeka\Entity\ItemSet` for those roles, ideally with an assertion scoped to its own rules. Jobs run as the user who started them (`application/data/scripts/perform-job.php` writes the job owner as the identity), so a job started by a global administrator is not affected, and the same job started by an editor is. Also `site_admin` can no longer update or delete resource classes and properties of vocabularies it does not own.
- `assets.use_externals` now defaults to `false`: core serves jQuery and its fonts locally unless the installation turns externals on.

## Shared events

Attach in `attachListeners(SharedEventManagerInterface $sharedEventManager)`:

```php
$sharedEventManager->attach(
    \Omeka\Api\Adapter\ItemAdapter::class,   // identifier: adapter or controller class, or '*'
    'api.search.query',                       // event name
    [$this, 'onSearchQuery']                  // callable receiving Laminas\EventManager\Event
);
```

Common events in 4.2.1 core (the same in 4.3.0). Not exhaustive: when a name is not listed, grep core for `trigger('` before saying it does not exist.

- **API** (`application/src`): `api.execute.pre`, `api.execute.post`, `api.search.query`, `api.search.query.finalize`, `api.find.query`, `api.find.post`, `api.hydrate.pre`, `api.hydrate.post`, `api.context`, `api.output.formats`, `api.output.serialize`, `api.preprocess_batch_update`.
- **Views** (`application/view`, triggered with `$this->trigger('...')`): `view.add.before|after`, `view.add.form.before|after`, `view.edit.before|after`, `view.edit.form.before|after`, `view.edit.page_actions`, `view.show.before|after`, `view.show.sidebar`, `view.show.page_actions`, `view.show.value`, `view.browse.before|after`, `view.browse.actions`, `view.details`, `view.batch_edit.before|after`, `view.manage_resources.before|after`, `view.manage_sites.before|after`, `view.layout`.
- **Representations and entities**: `rep.resource.json`, `rep.resource.display_values`, `rep.resource.title`, `rep.value.html`; `entity.persist|update|remove.pre|post` (Doctrine subscriber).
- **Other**: `user.login`, `user.logout`, `view.search.filters`, `view.advanced_search`, `media.ingest_file.pre|post`, `sql_filter.resource_visibility`.
- **Forms**: `form.add_elements`, `form.add_input_filters` (identifier is the form class, e.g. `\Omeka\Form\UserForm::class`).

Rules:

- The event identifier must match what the emitter uses: an adapter class for `api.*`; for `view.*` events fired through the `trigger` view helper (`application/src/View/Helper/Trigger.php`) it is the matched route's `controller` param, i.e. the controller name registered in `controllers` (for example `Omeka\Controller\Admin\Item`). Check the emitting call site.
- Listeners get an `Event`; read data with `$event->getParam('request')`, `getTarget()`, etc. Confirm param names at the call site.
- Do not rely on events that exist only in `develop`; check the tag you target.

## ACL

Core roles (`Omeka\Permissions\Acl`): `global_admin`, `site_admin`, `editor`, `reviewer`, `author`, `researcher`. Modules may add roles (`$acl->addRole('my_role', Acl::ROLE_EDITOR)` and `$acl->addRoleLabel(...)`) and rules via `$services->get('Omeka\Acl')`. Controllers dispatched through MVC are checked against the ACL on `dispatch`; controllers that are not registered as ACL resources are not blocked, so register yours (it happens automatically for entries in `controllers`) and still verify permissions for state-changing actions. See `omeka-s-security`.

## Packaging

A release ZIP contains a single top-level directory named exactly like the module directory (`MyModule/`) with `config/module.ini`, runtime `vendor/` if needed, and no tests or agent tooling. Omeka-S-Cli and Blueprints can install from such a ZIP URL.
