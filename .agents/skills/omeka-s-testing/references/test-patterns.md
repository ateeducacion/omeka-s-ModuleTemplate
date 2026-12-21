# Test patterns

## Core integration test skeleton (level B)

```php
namespace MyModuleTest;

use Omeka\Test\DbTestCase;

class ItemSearchTest extends DbTestCase
{
    public function testCreateAndSearchItem(): void
    {
        $api = self::getApplication()->getServiceManager()->get('Omeka\ApiManager');
        $title = $api->search('properties', ['term' => 'dcterms:title'])->getContent()[0];
        $item = $api->create('items', [
            'dcterms:title' => [['type' => 'literal', 'property_id' => $title->id(), '@value' => 'Fixture']],
        ])->getContent();
        $found = $api->search('items', ['id' => $item->id()])->getTotalResults();
        $this->assertSame(1, $found);
    }
}
```

`DbTestCase` rolls the transaction back after each test. Adapt namespace/autoloading to the module.

Permission tests: the shared test application made its ACL during installation, when every privilege is allowed. Core's own `TermOwnershipTest` (4.3.0) rebuilds it and signs in before asserting:

```php
$services = self::getApplication()->getServiceManager();
$services->get('Omeka\ModuleManager');            // marks Omeka as installed, so the new ACL gets the rules
$services->setAllowOverride(true);
$services->setService('Omeka\Acl', (new \Omeka\Service\AclFactory)($services, 'Omeka\Acl'));
$services->setAllowOverride(false);
// sign in as the user under test, e.g. through Omeka\AuthenticationService; restore the original ACL in tearDown()
```

## Controller test (level B)

Extend `Omeka\Test\AbstractHttpControllerTestCase`; dispatch with `$this->dispatch('/admin/...')` and assert on `assertResponseStatusCode()`. Authentication must be set up explicitly (log in a seeded user or set the identity on `Omeka\AuthenticationService`); verify ACL by repeating as a lower role and expecting denial. There is no rollback here: what a request writes is committed, so delete the records a test creates in `tearDown()` (core `VocabularyControllerTest`).

## Level A bootstrap

```php
require dirname(__DIR__) . '/vendor/autoload.php';
require_once __DIR__ . '/Support/Omeka/Module/AbstractModule.php';   // minimal stub
require_once dirname(__DIR__) . '/Module.php';
```

## Playwright

Install per project (`npm i -D @playwright/test`, `npx playwright install --with-deps chromium`), use `webServer` or a pre-started instance, and keep `baseURL` in an env var.
