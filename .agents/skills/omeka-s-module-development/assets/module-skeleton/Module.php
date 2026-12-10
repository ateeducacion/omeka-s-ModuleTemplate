<?php
declare(strict_types=1);

namespace MyModule;

use Laminas\EventManager\Event;
use Laminas\EventManager\SharedEventManagerInterface;
use Laminas\ServiceManager\ServiceLocatorInterface;
use Omeka\Module\AbstractModule;

class Module extends AbstractModule
{
    public function getConfig()
    {
        return include __DIR__ . '/config/module.config.php';
    }

    public function install(ServiceLocatorInterface $services)
    {
        // Create tables or seed settings. Keep it idempotent where possible.
    }

    public function uninstall(ServiceLocatorInterface $services)
    {
        // Remove only what this module created.
    }

    public function upgrade($oldVersion, $newVersion, ServiceLocatorInterface $services)
    {
        if (version_compare($oldVersion, '0.1.0', '<')) {
            // migration step
        }
    }

    public function attachListeners(SharedEventManagerInterface $sharedEventManager)
    {
        // Confirm the identifier and event name in the target Omeka S source first.
        $sharedEventManager->attach(
            \Omeka\Controller\Admin\Item::class,
            'view.show.after',
            [$this, 'onItemShowAfter']
        );
    }

    public function onItemShowAfter(Event $event)
    {
        $view = $event->getTarget();
        echo '<div class="my-module">' . $view->escapeHtml('Hello from MyModule') . '</div>';
    }
}
