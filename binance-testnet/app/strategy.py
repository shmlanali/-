def crossover(closes, fast, slow):
    if fast < 2 or slow <= fast or len(closes) < slow + 1:
        return None
    pf = sum(closes[-fast-1:-1]) / fast
    ps = sum(closes[-slow-1:-1]) / slow
    nf = sum(closes[-fast:]) / fast
    ns = sum(closes[-slow:]) / slow
    if pf <= ps and nf > ns: return "BUY"
    if pf >= ps and nf < ns: return "SELL"
    return None
