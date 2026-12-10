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

## Controller test (level B)

Extend `Omeka\Test\AbstractHttpControllerTestCase`; dispatch with `$this->dispatch('/admin/...')` and assert on `assertResponseStatusCode()`. Authentication must be set up explicitly (log in a seeded user or set the identity on `Omeka\AuthenticationService`); verify ACL by repeating as a lower role and expecting denial.

## Level A bootstrap

```php
require dirname(__DIR__) . '/vendor/autoload.php';
require_once __DIR__ . '/Support/Omeka/Module/AbstractModule.php';   // minimal stub
require_once dirname(__DIR__) . '/Module.php';
```

## Playwright

Install per project (`npm i -D @playwright/test`, `npx playwright install --with-deps chromium`), use `webServer` or a pre-started instance, and keep `baseURL` in an env var.
