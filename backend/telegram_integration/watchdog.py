"""Independent, persisted per-channel alerts; no user content or credentials in state."""
import logging
import time

from telegram_integration.health import PollingHealth

logger = logging.getLogger(__name__)


def _outage_text(problem):
    return (f'Тамбур: требуется внимание. {problem}. '
            'Автоматические повторы продолжаются. Требуется проверить связь и очередь.')


class MaxOutageNotifications:
    interval = 6 * 3600

    def __init__(self, delivery, save_state, send, clock):
        self.delivery, self.save_state, self.send, self.clock = delivery, save_state, send, clock

    def check(self, problems, now):
        previous = self.delivery.get('observed_since', {})
        observed = {problem: previous.get(problem, now) for problem in problems}
        if observed != previous:
            self.delivery['observed_since'] = observed
            self.save_state()

        last_attempt = self.delivery.get('attempted_at', self.delivery.get('sent_at'))
        if last_attempt is not None and now - last_attempt < self.interval:
            return

        reasons = [reason for reason, since in observed.items() if now - since >= self.interval]
        if not reasons:
            return
        problem = '. '.join(reasons)

        # A timeout may occur after MAX accepts the message. Persist the limit
        # before calling MAX so a retry or restart does not send a duplicate.
        self.delivery['attempted_at'] = now
        self.save_state()
        try:
            self.send(_outage_text(problem))
        except Exception as error:
            logger.error('Telegram watchdog delivery failed (channel=max, error=%s)', type(error).__name__)
        else:
            self.delivery.update(problem=problem, sent_at=self.clock())
        finally:
            self.delivery['attempted_at'] = self.clock()
            self.save_state()


class TelegramWatchdog:
    def __init__(self, status, state, senders, clock=time.time, media_status=None, storage_status=None):
        self.status, self.store, self.senders, self.clock = status, state, senders, clock
        self.media_status = media_status
        self.storage_status = storage_status
        self.state = state.read()
        self.state.setdefault('started_at', clock())
        self.state.setdefault('channels', {})
        self.max_notifications = None
        if 'max' in senders:
            self.max_notifications = MaxOutageNotifications(
                self.state['channels'].setdefault('max', {}), self.save_state, senders['max'], clock)

    def save_state(self):
        self.store.write(self.state)

    def problems(self, snapshot, now):
        problem = PollingHealth().problem(snapshot, now)
        if problem:
            yield problem
        if self.media_status is not None:
            from telegram_integration.media_status import TelegramMediaStatus
            problem = TelegramMediaStatus.problem(self.media_status.read(), now)
            if problem:
                yield problem
        if self.storage_status is not None:
            from media_storage.status import MediaReserveStatus
            problem = MediaReserveStatus.problem(self.storage_status.read(), now)
            if problem:
                yield problem

    def check(self):
        now = self.clock()
        snapshot = self.status.read()
        if not snapshot and now - self.state['started_at'] < 120:
            self.save_state()
            return
        problems = self.problems(snapshot, now)
        problem = next(problems, None)
        if self.max_notifications is not None:
            current_problems = (problem, *problems) if problem is not None else ()
            self.max_notifications.check(current_problems, now)
        if problem is None and (not snapshot.get('cycle_ok_at') or snapshot.get('error')
                                or snapshot.get('blocked_since') is not None
                                or snapshot.get('queue_error_since') is not None):
            # A restarted process or a new transient error is not a recovery.
            return
        for channel, send in self.senders.items():
            if channel == 'max':
                continue
            delivery = self.state['channels'].setdefault(channel, {})
            previous = delivery.get('problem')
            if problem is None and previous is None:
                continue
            # Email retries once per minute, repeats hourly and reports recovery.
            if now < delivery.get('retry_at', 0):
                continue
            if problem == previous and now - delivery.get('sent_at', 0) < 3600:
                continue
            text = (_outage_text(problem) if problem else
                    'Тамбур: приём сообщений и загрузка изображений снова работают; очереди медиа восстановлены. '
                    'Проверьте публикации за время сбоя: Telegram хранит ожидающие обновления ограниченное время.')
            try:
                send(text)
            except Exception as error:
                delivery['retry_at'] = now + 60
                logger.error('Telegram watchdog delivery failed (channel=%s, error=%s)', channel, type(error).__name__)
            else:
                delivery.update(problem=problem, sent_at=now, retry_at=0)
            self.save_state()


class EmailAlertSender:
    def __init__(self, recipient):
        self.recipient = recipient

    def __call__(self, text):
        from django.core.mail import get_connection, send_mail
        count = send_mail('Тамбур: состояние Telegram-бота', text, None, [self.recipient],
                          connection=get_connection(timeout=10), fail_silently=False)
        if count != 1:
            raise RuntimeError('Mail delivery was not accepted')


class MaxAlertSender:
    def __init__(self, client, chat_id):
        self.client, self.chat_id = client, chat_id

    def __call__(self, text):
        self.client.send(self.chat_id, text)
