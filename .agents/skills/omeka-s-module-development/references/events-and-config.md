# Module configuration keys, events, ACL

Verified against Omeka S v4.2.1 core source (`application/config/module.config.php`, `application/src`). Re-check when targeting another version.

## Top-level keys of `module.config.php`

Keys present in core's own `module.config.php` and used by modules:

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

Module-specific settings defaults are conventionally stored under a key named after the module (for example `'MyModule' => ['settings' => [...]]`); this is a community convention, not an Omeka requirement.

## Doctrine entities

```php
'entity_manager' => [
    'mapping_classes_paths' => [dirname(__DIR__) . '/src/Entity'],
    'proxy_paths' => [dirname(__DIR__) . '/data/doctrine-proxies'],
],
```

Core 4.2 requires `doctrine/orm ^2.11` and `doctrine/dbal ^2.13` (core `composer.json`). Create tables in `install()`; the schema is not generated automatically.

## Shared events

Attach in `attachListeners(SharedEventManagerInterface $sharedEventManager)`:

```php
$sharedEventManager->attach(
    \Omeka\Api\Adapter\ItemAdapter::class,   // identifier: adapter or controller class, or '*'
    'api.search.query',                       // event name
    [$this, 'onSearchQuery']                  // callable receiving Laminas\EventManager\Event
);
```

Names found in 4.2.1 core:

- **API** (`application/src`): `api.execute.pre`, `api.execute.post`, `api.search.query`, `api.search.query.finalize`, `api.find.query`, `api.find.post`, `api.hydrate.pre`, `api.hydrate.post`, `api.context`, `api.output.formats`, `api.output.serialize`, `api.preprocess_batch_update`.
- **Views** (`application/view`, triggered with `$this->trigger('...')`): `view.add.before|after`, `view.add.form.before|after`, `view.edit.before|after`, `view.edit.form.before|after`, `view.edit.page_actions`, `view.show.before|after`, `view.show.sidebar`, `view.show.page_actions`, `view.show.value`, `view.browse.before|after`, `view.browse.actions`, `view.details`, `view.batch_edit.before|after`, `view.manage_resources.before|after`, `view.manage_sites.before|after`, `view.layout`.
- **Forms**: `form.add_elements`, `form.add_input_filters` (identifier is the form class, e.g. `\Omeka\Form\UserForm::class`).

Rules:

- The event identifier must match what the emitter uses: an adapter class for `api.*`; for `view.*` events fired through the `trigger` view helper (`application/src/View/Helper/Trigger.php`) it is the matched route's `controller` param, i.e. the controller name registered in `controllers` (for example `Omeka\Controller\Admin\Item`). Check the emitting call site.
- Listeners get an `Event`; read data with `$event->getParam('request')`, `getTarget()`, etc. Confirm param names at the call site.
- Do not rely on events that exist only in `develop`; check the tag you target.

## ACL

Core roles (`Omeka\Permissions\Acl`): `global_admin`, `site_admin`, `editor`, `reviewer`, `author`, `researcher`. Modules may add roles (`$acl->addRole('my_role', Acl::ROLE_EDITOR)` and `$acl->addRoleLabel(...)`) and rules via `$services->get('Omeka\Acl')`. Controllers dispatched through MVC are checked against the ACL on `dispatch`; controllers that are not registered as ACL resources are not blocked, so register yours (it happens automatically for entries in `controllers`) and still verify permissions for state-changing actions. See `omeka-s-security`.

## Packaging

A release ZIP contains a single top-level directory named exactly like the module directory (`MyModule/`) with `config/module.ini`, runtime `vendor/` if needed, and no tests or agent tooling. Omeka-S-Cli and Blueprints can install from such a ZIP URL.
