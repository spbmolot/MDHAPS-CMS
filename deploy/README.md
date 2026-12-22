# Установка и эксплуатация MDHAPS

[Installation](../docs/en/installation.md) · [Production](../docs/en/production.md) · [Backup and recovery](../docs/en/recovery.md)

## Локальная проверка

Откройте корень распакованного архива или клона, подготовьте [зависимости](../docs/ru/installation.md) и запустите проверку окружения.

```sh
node install.js --check
```

Для локального сайта выполните `node install.js`, затем `node start.js`. При первой установке создайте собственного администратора.

## Развёртывание на сервере

Используйте локальную копию проверенного выпуска. Перед запуском изучите параметры и системные требования в [руководстве по эксплуатации](../docs/ru/production.md).

| Действие | Linux | Windows Server |
| --- | --- | --- |
| Установка | [install.sh](installers/install.sh) | [install.ps1](installers/install.ps1) |
| Обновление | [update.sh](installers/update.sh) | [update.ps1](installers/update.ps1) |

Сохраните базу данных, настройки и загрузки. До обновления рабочего сайта проверьте [восстановление](../docs/ru/recovery.md) на отдельном стенде. После запуска проверьте вход, публикацию и [мониторинг](../docs/monitoring.md).
