[English](README.md) | [Русский](README.ru.md)

# Навык Kiri Container Runtime

Агентский навык для ИИ-программистов: создавать, тестировать, отлаживать и оптимизировать контейнеризированные приложения на [Kiri](https://runkiri.com/) с помощью согласованных и повторяемых workflow. Покрывает запуск, инспекцию, Compose, сборки, локальные домены, Kubernetes и диагностику Docker-совместимыми командами.

Навык не хранит версию или адреса документации как истину. При каждом использовании `scripts/kiri_facts.py` сам находит официальный сайт, документацию, API релизов и фид контрольных сумм через метаданные GitHub-репозитория, сверяет их с локальной установкой и сообщает о расхождении. Если источники переехали, навык последует за ними без правки файлов.

## Зачем он нужен

- **Docker-совместимость:** `docker --context kiri ...` и `kiri ...` для жизненного цикла контейнеров, Compose и сборок.
- **Актуальность без обновлений:** адреса и версии определяются в рантайме, а не зашиты в текст.
- **Разные платформы:** Linux работает на ядре хоста, macOS — в небольшой VM, Windows — внутри WSL2. Актуальная матрица команд берется из живой документации.
- **Безопасные операции:** явный выбор движка, проверка контекста, smoke-контейнеры, диагностика без токенов и честные режимы отказов.
- **Готов к агентам:** один вызов `kiri_brief.py` возвращает стадию, риски, следующие действия и проверки; `SKILL.md` — жёсткий контракт.
- **Workflow для агентов:** create, test, debug и optimize используют один планировщик, один контекст движка и одно правило проверки.
- **Покрытие текущего релиза:** сборки Forge, `kiri engine`, `kiri doctor`, `kiri scan`, `kiri registry` и `kiri storage` — вместе со стабильным Docker-совместимым путём.
- **Декларативная адаптация:** `templates/project-adoption.yaml` и `scripts/kiri_apply.py` покрывают новый проект, добавление Kiri в существующий и миграцию без захардкоженных путей.
- **DevOps/инфраструктура:** базовый хост, reverse proxy, TLS, бэкапы, наблюдаемость, rollout и rollback, incident-ранбуки.
- **Учитывает стадию:** install, upgrade, остановленный движок, сломанный контекст, CI, инцидент, миграция, живая нагрузка, простой и пустой хост — у каждого свой playbook.

## Установка

Через [Agent Skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add DemumuMind/kiri-container-runtime-skill
```

Для Hermes Agent — скопируйте каталог в дерево навыков:

```bash
git clone https://github.com/DemumuMind/kiri-container-runtime-skill.git
mkdir -p ~/.hermes/skills/software-development
cp -R kiri-container-runtime-skill ~/.hermes/skills/software-development/kiri-container-runtime
```

Перезапустите сессию агента, чтобы каталог навыков обновился.

## Требования

| Требование | Зачем |
| --- | --- |
| Python 3, стандартная библиотека | Резолвер источников без внешних пакетов |
| Доступ в интернет | Для живых проверок; без сети режим `degraded` указывается явно |
| `GITHUB_TOKEN` или `GH_TOKEN` (опционально) | Снимает лимит анонимного GitHub API; используется только для `api.github.com` |
| Один локальный env-файл | Скопируйте `.env.example` в `.env` (git-ignored) или задайте `KIRI_ENV_FILE`; читает только `scripts/kiri_secrets.py` |
| Установленный Kiri | `kiri` — предмет навыка |
| Docker CLI с контекстами | Контекст `kiri` указывает на сокет движка |
| POSIX shell | Для дополнительных скриптов проверки и контекста |

## Секреты

Одна точка доступа: `scripts/kiri_secrets.py`. Сначала читается реальное
окружение процесса, затем `KIRI_ENV_FILE` или `.env` в корне навыка. Локальные
токены живут только в этом файле (git-ignored) или во внешнем файле; CI
передаёт `GITHUB_TOKEN` из токена workflow. Не дублируйте токены в скриптах,
шаблонах, README и сообщениях коммитов. Единственная коммитируемая форма —
`.env.example`.

```bash
# из корня навыка
cp .env.example .env
# отредактируйте .env локально; не коммитьте его
```

Сам Kiri ставится с [runkiri.com/download](https://runkiri.com/download/) или официальным установщиком:

```bash
curl -fsSL https://runkiri.com/install.sh | bash
```

## Быстрый старт

Задайте `SKILL_DIR` — каталог, куда установлен навык (путь Hermes показан по
умолчанию). Команды запускаются из каталога проекта, который адаптируете.
В остальном README и в `SKILL.md` `<skill_dir>` означает тот же каталог;
`$SKILL_DIR` — только shell-форма этого пути.

```bash
export SKILL_DIR="${SKILL_DIR:-$HOME/.hermes/skills/software-development/kiri-container-runtime}"

# 1. Один вызов — полная картина: стадия, риски, действия, проверки
python3 "$SKILL_DIR/scripts/kiri_brief.py"

# 2. Глубокая проверка источников при необходимости
python3 "$SKILL_DIR/scripts/kiri_facts.py"

# 2b. План адаптации проекта (новый / добавление / миграция)
python3 "$SKILL_DIR/scripts/kiri_apply.py" --project . --mode auto
# добавьте --write после закрытия блокирующих значений

# 3. Работа через контекст kiri
docker --context kiri run --rm alpine echo KIRI_OK
docker --context kiri compose -f "$SKILL_DIR/templates/compose-smoke.yaml" up -d
docker --context kiri compose -f "$SKILL_DIR/templates/compose-smoke.yaml" down
```

Агент читает сначала `stage`, выполняет `next_actions` по порядку и заканчивает `verification`. Вопрос оператору задаётся только тогда, когда brief не знает значение (образ, порт, ключи), или перед необратимым внешним действием.

## Workflow для агентов

Один планировщик возвращает упорядоченный план с gate для четырёх повторяемых циклов:

```bash
python3 "$SKILL_DIR/scripts/kiri_workflow.py" --task create --project .
python3 "$SKILL_DIR/scripts/kiri_workflow.py" --task test --project . --image app:test --command "pytest -q"
python3 "$SKILL_DIR/scripts/kiri_workflow.py" --task debug --project .
python3 "$SKILL_DIR/scripts/kiri_workflow.py" --task optimize --project . --image app:candidate
```

- **Create** — план адаптации (возвращает `mode` и `blockers`), запись контракта, сборка и запуск с явным именем проекта. Для adopt/migrate передайте `--compose`, для migrate — `--migration-target`, если план этого требует.
- **Test** — собрать запускаемый образ, прогнать тесты в чистом контейнере, проверить локальный образ.
- **Debug** — стадия → контейнеры → логи → shell только при необходимости → диагностика → redacted report.
- **Optimize** — выбрать Forge или BuildKit, измерить размер/ресурсы, сканировать, менять одну переменную, повторять.

Полные критерии — в [`references/agent-workflows.md`](references/agent-workflows.md). Планировщик ничего не выполняет и не меняет проект.

## Состав репозитория

| Путь | Назначение |
| --- | --- |
| `SKILL.md` | Контракт агента: первый вызов, карта стадий, процедура, безопасность, проверка |
| `references/workflows.md` | Playbook по стадиям с критериями завершения |
| `references/agent-workflows.md` | Циклы create, test, debug и optimize с gate |
| `references/audit.md` | Процедура аудита репозитория по живым источникам |
| `references/adoption.md` | Как агент применяет YAML-контракт к реальным проектам |
| `references/failures.md` | Симптом → проверка → фикс → верификация |
| `references/integrations.md` | CI, SDK, systemd, сборки, несколько проектов, публичный доступ |
| `references/devops.md` | DevOps/инфраструктура: хост, деплой, бэкапы, наблюдаемость, rollout, recovery |
| `references/container-build-disk.md` | Контекст сборки, кэш Dockerfile, лимиты Compose и гигиена диска |
| `references/cli.md` | Шаблоны команд; источник — живые доки |
| `references/linux.md` | Linux: сокет, контекст, группа, обновления |
| `references/platforms.md` | Особенности платформ; источник — живые доки |
| `scripts/kiri_brief.py` | Один вызов: стадия, риски, действия, проверки |
| `scripts/kiri_workflow.py` | Планировщик create/test/debug/optimize |
| `scripts/kiri_facts.py` | Динамическое обнаружение источников и сверка версий |
| `scripts/kiri_secrets.py` | Единый доступ к секретам: окружение, затем `KIRI_ENV_FILE`/`.env` |
| `.env.example` | Безопасная форма для локальных секретов; настоящий `.env` игнорируется |
| `scripts/kiri-doctor.sh` | Проверка здоровья и smoke-контейнер |
| `scripts/kiri-context.sh` | Идемпотентное создание/выбор контекста |
| `templates/compose-smoke.yaml` | Минимальный Compose-стек |
| `templates/project-adoption.yaml` | Декларативный контракт: новый проект / добавление / миграция |
| `scripts/kiri_apply.py` | Чтение YAML, определение профиля, план и запись |
| `templates/github-actions.yml` | CI-шаблон с быстрым провалом по стадии |
| `tests/test_facts.py` | Тест переезда источников и деградации сети |
| `tests/test_brief.py` | Тест приоритета стадий и контракта агента |
| `tests/test_workflow.py` | Тест планировщика create/test/debug/optimize |
| `tests/test_apply.py` | Тест YAML, определения профиля и безопасной записи |
| `.github/workflows/source-watch.yml` | Ежедневная проверка дрейфа |
| `.github/workflows/ci.yml` | Тесты, компиляция Python и проверка YAML на push |
| `.github/workflows/kiri-smoke.yml` | Ручной smoke-прогон Kiri на GitHub-hosted runner |
| `.github/workflows/kiri-smoke-reusable.yml` | Общий smoke-job для локального workflow и шаблона |

## Как работает актуальность

Единственная константа — идентификатор репозитория Kiri на GitHub (`KIRI_BOOTSTRAP_REPO`, при переезде репозитория переменная окружения меняет его). Из его метаданных навык берет домашнюю страницу, ветку и API релизов; со страницы — ссылки на документацию, установщик и контрольные суммы. Каждый источник хешируется, адреса печатаются в `discovery.resolved_urls`, а версия сравнивается с локальной.

Если репозиторий переехал или добавил новую версию, правки в навыке не нужны. Если найденная CLI-ссылка начинает отдавать 404, resolver пробует docs-поддомен, `/docs/cli/` и `/cli/` на том же хосте, прежде чем уйти в `degraded`. Если недоступен сам bootstrap — режим `degraded` называет конкретный источник, и ответ опирается только на локальный `kiri --help`.

## DevOps и инфраструктура

Kiri — однохостовый рантайм, не оркестратор. DevOps-слой покрывает то, что вокруг контейнера:

| Зона | Что даёт скилл |
| --- | --- |
| Базовый хост | Non-root deploy-пользователь, границы группы `kiri`, firewall, log rotation, алерты по диску |
| Деплой | Имя Compose-проекта, pinned-теги, reverse proxy, порты на `127.0.0.1` |
| Состояние | Named volumes, нативные дампы БД, бэкапы вне хоста, проверка restore |
| Наблюдаемость | Healthcheck, `kiri stats`, логи движка, метрики хоста, путь алертов |
| Доставка | CI smoke gate, иммутабельные теги, `up -d --no-deps`, тег для отката |
| Обновление | Пакетный апгрейд без тихого рестарта движка; окно и проверка |
| Инцидент | Восстановление по слоям, один фикс за итерацию, redacted `kiri diag report` |

Полный ранбук — [`references/devops.md`](references/devops.md). Там явно отмечены границы: не multi-node планировщик, не CRI-бэкенд, без GPU passthrough, не песочница для враждебного кода.

## Ключевые слова

kiri container runtime, runkiri, kiri skill, agent skill, docker desktop alternative, orbstack alternative, containers, docker cli, compose, buildx, linux containers, rust runtime, agent workflows, create, test, debug, optimize, devops agent, infrastructure, platform engineering, sre, ci-cd, observability, self-hosted, hermes agent skill.

## Лицензия

MIT — DemumuMind.
