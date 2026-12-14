---
name: personal-skill-creator
description: Создание, изменение и проверка скиллов для Codex, OpenCode и Claude Code, включая личные обёртки над внешними скиллами.
---

# Проверка скилла

Выбери каталог базы `base` по текущему агенту.

- Codex — `"${CODEX_HOME:-$HOME/.codex}/skills/skill-creator"`
- OpenCode — `"${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skill-bases/skill-creator"`
- Claude Code — `"${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skill-bases/skill-creator"`

Прочитай `$base/SKILL.md`. Пути к ресурсам разрешай от каталога базы. При создании навыка учитывай формат и каталог целевого агента. Для Claude Code личные навыки лежат в `"${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"`.

Для валидации используй Python с PyYAML. В Claude Code задай `venv="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/venvs/skill-creator"`, в Codex и OpenCode — `venv="${CODEX_HOME:-$HOME/.codex}/venvs/skill-creator"`.

```sh
"$venv/bin/python" "$base/scripts/quick_validate.py" <каталог-скилла>
```

Если окружение ещё не создано, подготовь его один раз.

```sh
python3 -m venv "$venv"
"$venv/bin/python" -m pip install PyYAML==6.0.3
```

## Личные обёртки

Обёртке дай собственное имя. В описании укажи пользовательские задачи, по которым агент должен её выбирать. В тексте укажи точный путь к базовому SKILL.md и опиши только личные дополнения. Загружай базу один раз за задачу и разрешай её ссылки и скрипты от её каталога.

В каталоге активных скиллов оставь одну точку входа для этого сценария. Если исходник базы доступен в репозитории, сошлись на него напрямую. Для локальной установки сохрани файлы базы и отключи её самостоятельный выбор в настройках агента. Проверь доступность базы и её ресурсов, а также список активных скиллов после повторной установки.
