"""Shared monotonic audit deadline with a reporting reserve and cancellation."""
import time

class BudgetExceeded(RuntimeError):
    pass

class AuditBudget:
    def __init__(self, seconds=180, report_reserve=15, cancel_event=None):
        self.started = time.monotonic()
        self.seconds = min(max(float(seconds), .1), 240)
        self.report_reserve = min(max(float(report_reserve), 0), self.seconds / 3)
        self.deadline = self.started + self.seconds - self.report_reserve
        self.cancel_event = cancel_event
        self.stop_reason = None

    def remaining(self):
        return max(0, self.deadline - time.monotonic())

    def check(self):
        if self.cancel_event and self.cancel_event.is_set():
            self.stop_reason = "cancelled"
            raise BudgetExceeded("Audit cancelled; retaining captured observations")
        if self.remaining() <= 0:
            self.stop_reason = "deadline"
            raise BudgetExceeded("Observation deadline reached; time reserved for partial report")
