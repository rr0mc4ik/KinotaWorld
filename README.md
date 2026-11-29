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

## Обновление сборки (для автора)

- Добавить мод: `packwiz modrinth add <slug>` / `packwiz curseforge add <project>` / `packwiz url add ...`
- После ручных изменений файлов: `packwiz refresh`
- Закоммитить и запушить `pack.toml`, `index.toml`, `.pw.toml`/файлы.
- Для ручного канала: обновить `KinotaWorld-manual.zip` в GitHub Release.

> Примечание: 8 jar без метаданных хостятся как ассеты релиза `files-v1`.
