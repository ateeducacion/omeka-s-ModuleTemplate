<?php
declare(strict_types=1);

namespace MyModule;

return [
    'view_manager' => [
        'template_path_stack' => [
            dirname(__DIR__) . '/view',
        ],
    ],
    // 'controllers' => ['factories' => [Controller\IndexController::class => Service\IndexControllerFactory::class]],
    // 'entity_manager' => ['mapping_classes_paths' => [dirname(__DIR__) . '/src/Entity']],
];
