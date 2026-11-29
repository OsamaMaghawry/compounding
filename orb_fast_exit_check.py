import sys; sys.argv=["x"]
src=open("orb_fast_exit.py").read().split("TESTS = [")[0]
exec(src)
for name, base, cut in (("15-min 1-min confirm", run15({}), run15({"fail_exit_min": 999})),
                        ("Higher version", run5({}), run5({"fail_exit_min": 999}))):
    b = {(t["ticker"], t["day"], t["side"]): t for t in base}
    cutted = [(t, b[(t["ticker"], t["day"], t["side"])]) for t in cut if t["r"] < -0.05 and t["exit_m"] < b[(t["ticker"], t["day"], t["side"])]["exit_m"]]
    n = len(cutted); full_stop = sum(o_["r"] <= -0.9 for _, o_ in cutted); win = sum(o_["r"] > 0.05 for _, o_ in cutted)
    tgt = sum(o_["targets_hit"] >= 1 if "targets_hit" in o_ else o_["r"] > 0.9 for _, o_ in cutted)
    print(name, f"trades cut early: {n} | without the cut: {full_stop} ({full_stop/n*100:.0f}%) went on to the full stop, "
          f"{win} ({win/n*100:.0f}%) became winners, {tgt} ({tgt/n*100:.0f}%) reached the target")
