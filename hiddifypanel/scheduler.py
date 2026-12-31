from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger

_scheduler: BackgroundScheduler | None = None


def init_app(app):
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    from hiddifypanel.panel import usage
    from hiddifypanel.panel.cli import backup_task
    from hiddifypanel.panel.usage import run_once

    def run_in_app_context(func, *args, **kwargs):
        with app.app_context():
            return func(*args, **kwargs)

    scheduler = BackgroundScheduler(job_defaults={"max_instances": 1, "coalesce": True, "misfire_grace_time": 30})

    scheduler.add_job(
        run_in_app_context,
        args=(usage.update_local_usage,),
        trigger=IntervalTrigger(seconds=60),
        id="update_usage",
        name="update usage",
    )
    # Several granian workers (a parent panel with many users) each have this scheduler: the backup and the Telegram
    # notices run in one of them (run_once: the lock stays an hour, so a worker a moment late does not run them again).
    scheduler.add_job(
        run_in_app_context,
        args=(run_once, "once-backup-task", 3600, backup_task),
        trigger=CronTrigger(hour="*/6", minute="0"),
        id="backup_task",
        name="backup_task",
    )

    def telegram_notify():
        from hiddifypanel.models import ConfigEnum, hconfig

        # Importing the bot loads telebot: only on panels that have one.
        if hconfig(ConfigEnum.telegram_bot_token):
            from hiddifypanel.panel.commercial.telegrambot import notify

            notify.run()

    # Telegram: users whose package is ending hear about it, and their admins get one summary.
    scheduler.add_job(
        run_in_app_context, args=(run_once, "once-tgbot-notify", 3600, telegram_notify), trigger=CronTrigger(hour="10", minute="0"), id="tgbot_notify", name="telegram expiry notices"
    )

    def telegram_outage():
        from hiddifypanel.models import ConfigEnum, hconfig

        if hconfig(ConfigEnum.telegram_bot_token):
            from hiddifypanel.panel.commercial.telegrambot import outage

            outage.check()

    # Telegram: the server's proxy services down for a while (and back) are told to the admins and recent users.
    scheduler.add_job(
        run_in_app_context, args=(run_once, "once-tgbot-outage", 100, telegram_outage), trigger=IntervalTrigger(minutes=2), id="tgbot_outage", name="telegram outage notices"
    )

    def telegram_servers(job: str):
        from hiddifypanel.models import ConfigEnum, hconfig

        if hconfig(ConfigEnum.telegram_bot_token):
            from hiddifypanel.panel.commercial.telegrambot import servers

            getattr(servers, job)()

    # Telegram, Advanced mode only (the jobs return at once otherwise): remote nodes that stop answering (and come
    # back) are told to the operators; every admin gets a morning report of their day.
    scheduler.add_job(
        run_in_app_context, args=(run_once, "once-tgbot-nodes", 150, telegram_servers, "watch_nodes"), trigger=IntervalTrigger(minutes=3), id="tgbot_nodes", name="telegram node alerts"
    )
    scheduler.add_job(
        run_in_app_context, args=(run_once, "once-tgbot-morning", 3600, telegram_servers, "morning_report"), trigger=CronTrigger(hour="8", minute="0"), id="tgbot_morning", name="telegram morning report"
    )

    def telegram_updates():
        from hiddifypanel.models import ConfigEnum, hconfig

        if hconfig(ConfigEnum.telegram_bot_token):
            from hiddifypanel.panel.commercial.telegrambot import updates

            updates.watch_updates()

    # Telegram: the panel updates started from the bot, watched until each one is over (also after the panel's own
    # restart during an update); nothing to do while none is waiting.
    scheduler.add_job(run_in_app_context, args=(run_once, "once-tgbot-updates", 50, telegram_updates), trigger=IntervalTrigger(minutes=1), id="tgbot_updates", name="telegram panel updates")

    def telegram_guard():
        from hiddifypanel.models import ConfigEnum, hconfig

        if hconfig(ConfigEnum.telegram_bot_token):
            from hiddifypanel.panel.commercial.telegrambot import guard

            guard.sweep()

    # Telegram, Advanced mode and its own switch: users whose package ended leave the subscribers group (daily).
    scheduler.add_job(run_in_app_context, args=(run_once, "once-tgbot-guard", 3600, telegram_guard), trigger=CronTrigger(hour="4", minute="30"), id="tgbot_guard", name="telegram subscribers group")

    from hiddifypanel.proxy_v3 import config_health

    # Config health: every config of the subscription tested from the server, a few minutes after a start and every
    # 6 hours; the super admins hear (Telegram) when configs break. Only when an admin turned it on (config_health_enable).
    scheduler.add_job(run_in_app_context, args=(config_health.run_scheduled,), trigger=IntervalTrigger(hours=6, jitter=600), id="config_health", name="config health")
    scheduler.add_job(
        run_in_app_context,
        args=(config_health.run_scheduled,),
        trigger=DateTrigger(run_date=datetime.now() + timedelta(minutes=5)),
        id="config_health_startup",
        name="config health after start",
    )

    from hiddifypanel.hutils.network import server_ip_sync

    # The server's addresses: new ones stored, the ones it no longer has removed (soon after a start, then every 5 minutes).
    scheduler.add_job(
        run_in_app_context,
        args=(run_once, "once-server-ips", 240, server_ip_sync.sync_all),
        trigger=IntervalTrigger(minutes=5),
        next_run_time=datetime.now() + timedelta(seconds=30),
        id="server_ips_sync",
        name="server IPs sync",
    )

    from hiddifypanel.panel import domain_watch

    # The domains in DNS: gone ones and ones that point elsewhere are kept for the Domains page and told (bell, Telegram).
    # DNS is asked every half an hour, every 3 minutes only to make sure of a new problem (domain_watch.run_when_due).
    scheduler.add_job(
        run_in_app_context,
        args=(run_once, "once-domain-watch", 150, domain_watch.run_when_due),
        trigger=IntervalTrigger(minutes=3),
        next_run_time=datetime.now() + timedelta(seconds=45),
        id="domain_watch",
        name="domains in DNS",
    )

    from hiddifypanel.hutils import short_link

    # Short links: HAProxy's in-memory map follows redis (expired ones out; live ones back after an HAProxy restart).
    scheduler.add_job(short_link.sync, trigger=IntervalTrigger(seconds=60), id="short_links_sync", name="short links sync")

    from hiddifypanel.acme import challenges, renew

    # ACME: pending HTTP-01 challenges back into HAProxy's in-memory map after a restart; certificates renewed twice a
    # day (and once soon after the panel starts: new domains, an install or an upgrade).
    scheduler.add_job(challenges.sync, trigger=IntervalTrigger(seconds=60), id="acme_challenges_sync", name="ACME challenges sync")
    scheduler.add_job(run_in_app_context, args=(renew.run,), trigger=IntervalTrigger(hours=12, jitter=1800), id="acme_renew", name="ACME renew")
    scheduler.add_job(
        run_in_app_context,
        args=(renew.run,),
        trigger=DateTrigger(run_date=datetime.now() + timedelta(seconds=90)),
        id="acme_renew_startup",
        name="ACME renew after start",
    )

    scheduler.start()
    _scheduler = scheduler
    logger.info("APScheduler started: jobs={}", [j.id for j in scheduler.get_jobs()])
    return scheduler
