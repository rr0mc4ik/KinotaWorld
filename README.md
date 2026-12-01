# KinotaWorld

Сборка Minecraft **1.21.1 + NeoForge 21.1.267** (Prism/ElyPrismLauncher).

## Автоустановка (Prism / ElyPrismLauncher)

1. Скачай `KinotaWorld-Prism-bootstrap.zip` из [Releases](https://github.com/rr0mc4ik/KinotaWorld/releases/latest).
2. В лаунчере: **Add Instance → Import from zip** → выбери скачанный zip.
3. Запусти инстанс. При запуске `packwiz-installer` автоматически скачает моды и файлы сборки.

При следующих запусках сборка будет проверять обновления из этого репозитория (`pack.toml` в ветке `main`).

## Ручная установка (другие лаунчеры/вручную)

1. Скачай `KinotaWorld-manual.zip` из [Releases](https://github.com/rr0mc4ik/KinotaWorld/releases/latest).
2. Создай инстанс Minecraft **1.21.1** с **NeoForge 21.1.267**.
3. Распакуй содержимое архива в папку `.minecraft`/`minecraft` инстанса (папки `mods`, `config`, `kubejs` и т.д.).

## Что входит в packwiz-пакет

- `mods/*.pw.toml` — метаданные модов (скачивание с Modrinth/CurseForge/Release assets)
- `config/`, `defaultconfigs/`, `kubejs/`, `resourcepacks/`, `shaderpacks/`, `patchouli_books/`
- `pack.toml`, `index.toml` — индекс packwiz

## Оптимизация и стабильность (v1.1.0)

Моды не удалялись — только добавлены оптимизаторы и исправлены метаданные.

- **Производительность:** FerriteCore, ModernFix, EntityCulling, ImmediatelyFast, BadOptimizations, Noisium, Clumps, Dynamic FPS (в дополнение к уже бывшим Sodium и Lithium)
- **Стабильность:** Neruina (перехват падений тикающих сущностей) и его зависимость Configurable
- **Исправлено:** `Immersive Chromeware` и `Psionic Utilities` отсутствовали в `index.toml` (не устанавливались) — добавлены; у `Immersive Chromeware` был плейсхолдер `hash = "$hash"` — проставлен реальный SHA-512; четыре EMC-аддона были `side = "server"` и не попадали на клиент — теперь `both` (как у `emc-for-spectrum`).

## Обновление сборки (для автора)

- Добавить мод: `packwiz modrinth add <slug>` / `packwiz curseforge add <project>` / `packwiz url add ...`
- После ручных изменений файлов: `packwiz refresh`
- Закоммитить и запушить `pack.toml`, `index.toml`, `.pw.toml`/файлы.
- Для ручного канала: обновить `KinotaWorld-manual.zip` в GitHub Release.

> Примечание: часть jar без метаданных Modrinth/CurseForge хостится как ассеты релизов `files-v1` и `v1.0.0`.

> Важно (Windows): хеши в `index.toml` считаются от содержимого в Git (LF). При `core.autocrlf=true` `packwiz refresh` может посчитать их с CRLF и сломать установку — пересоздавай индекс с LF-переводами строк.
