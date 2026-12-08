"""Bounded interactive admission for the API process, with idempotent cleanup."""
from collections import Counter, deque
import os
from threading import Condition


class QueueFull(RuntimeError):
    pass


def _limit(name, default, minimum):
    try:
        return max(minimum, int(os.getenv(name, default)))
    except ValueError:
        return default


class GenerationQueue:
    def __init__(self):
        self.condition = Condition()
        self.running = Counter()
        self.waiting = deque()

    def _promote(self):
        for ticket in list(self.waiting):
            if sum(self.running.values()) >= _limit('GENERATION_MAX_RUNNING', 2, 1):
                break
            if self.running[ticket.tenant] < _limit('GENERATION_USER_MAX_RUNNING', 1, 1):
                self.waiting.remove(ticket)
                self.running[ticket.tenant] += 1
                ticket.state = 'running'
        self.condition.notify_all()

    def admit(self, tenant):
        with self.condition:
            can_run = (sum(self.running.values()) < _limit('GENERATION_MAX_RUNNING', 2, 1)
                       and self.running[tenant] < _limit('GENERATION_USER_MAX_RUNNING', 1, 1))
            if not can_run and (len(self.waiting) >= _limit('GENERATION_MAX_WAITING', 4, 0)
                                or sum(t.tenant == tenant for t in self.waiting) >= _limit('GENERATION_USER_MAX_WAITING', 1, 0)):
                raise QueueFull('La file de génération est pleine. Réessaie dans quelques instants.')
            ticket = Ticket(self, tenant, 'running' if can_run else 'waiting')
            if can_run:
                self.running[tenant] += 1
            else:
                self.waiting.append(ticket)
            return ticket

    def busy(self, tenant):
        with self.condition:
            return bool(self.running[tenant] or any(t.tenant == tenant for t in self.waiting))


class Ticket:
    def __init__(self, queue, tenant, state):
        self.queue, self.tenant, self.state = queue, tenant, state

    def wait(self, timeout=5):
        with self.queue.condition:
            if self.state == 'waiting':
                self.queue.condition.wait(timeout)
            return self.state == 'running'

    def close(self):
        with self.queue.condition:
            if self.state == 'closed':
                return
            if self.state == 'waiting':
                self.queue.waiting.remove(self)
            else:
                self.queue.running[self.tenant] -= 1
                if not self.queue.running[self.tenant]:
                    del self.queue.running[self.tenant]
            self.state = 'closed'
            self.queue._promote()
