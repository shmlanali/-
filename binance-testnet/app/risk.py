from datetime import date

class RiskGuard:
    def __init__(self, daily_loss_pct, risk_pct, exposure_pct, max_notional):
        self.daily_loss_pct = daily_loss_pct
        self.risk_pct = risk_pct
        self.exposure_pct = exposure_pct
        self.max_notional = max_notional
        self.day = date.today()
        self.start_equity = None
        self.halted = False

    def check(self, equity, notional, exposure):
        today = date.today()
        if today != self.day:
            self.day, self.start_equity, self.halted = today, equity, False
        if self.start_equity is None: self.start_equity = equity
        if self.halted: return False, "Daily risk halt active"
        if equity <= 0: return False, "Equity must be positive"
        loss = max(0, (self.start_equity-equity)/self.start_equity*100)
        if loss >= self.daily_loss_pct:
            self.halted = True
            return False, "Daily loss limit reached"
        if notional > min(self.max_notional, equity*self.risk_pct/100):
            return False, "Order exceeds per-trade budget"
        if exposure + notional > equity*self.exposure_pct/100:
            return False, "Exposure cap would be exceeded"
        return True, "OK"
