"""P284: reference vectors for FMAPyRandom (CPython 3.12 random.Random).

    python tools/P242_City_WaveFour/world/pyrandom_vectors.py

Writes work/gated/runtime_city/pyrandom_vectors.json: for each seed (five
ints and two strings) 2000 mixed draws made with the methods the city
generator uses (random, getrandbits, randrange, randint, choice, shuffle,
uniform, gauss, choices with weights/cum_weights, sample), with their arguments
and results.  The MAPyRandomCheck commandlet replays them in C++ and must
print `PYRANDOM OK n of n`.

Integer results are stored as decimal strings so 64-bit getrandbits values
survive JSON/UE's double-backed numbers exactly; argument ints are small.
"""
import argparse
import json
import math
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
OUT = ROOT / "work" / "gated" / "runtime_city" / "pyrandom_vectors.json"

INT_SEEDS = ["0", "1", "2611", str(2 ** 40 + 7), "-5"]
STR_SEEDS = ["city:2611", "barricades:2611:tree"]
DRAWS = 2000

OPS = [
    "random", "getrandbits", "randrange1", "randrange", "randint", "choice",
    "shuffle", "uniform", "gauss", "choices", "sample",
]
OP_WEIGHTS = [10, 9, 5, 8, 8, 9, 7, 9, 7, 15, 9]


def make_draws(seed_kind, seed):
    r = random.Random(int(seed) if seed_kind == "int" else seed)
    arg = random.Random("vectors:" + seed_kind + ":" + seed)
    draws = []
    for _ in range(DRAWS):
        op = arg.choices(OPS, weights=OP_WEIGHTS, k=1)[0]
        if op == "random":
            draws.append({"op": op, "result": r.random()})
        elif op == "getrandbits":
            k = arg.randint(0, 64)
            draws.append({"op": op, "k": k, "result": str(r.getrandbits(k))})
        elif op == "randrange1":
            stop = arg.randint(1, 500)
            draws.append({"op": op, "stop": stop, "result": str(r.randrange(stop))})
        elif op == "randrange":
            start = arg.randint(-50, 50)
            if arg.random() < 0.5:
                stop = start + arg.randint(1, 60)
                step = arg.randint(1, 7)
            else:
                stop = start - arg.randint(1, 60)
                step = -arg.randint(1, 7)
            draws.append({
                "op": op, "start": start, "stop": stop, "step": step,
                "result": str(r.randrange(start, stop, step)),
            })
        elif op == "randint":
            a = arg.randint(-100, 100)
            b = a + arg.randint(0, 200)
            draws.append({"op": op, "a": a, "b": b, "result": str(r.randint(a, b))})
        elif op == "choice":
            n = arg.randint(1, 60)
            draws.append({"op": op, "n": n, "result": str(r.choice(list(range(n))))})
        elif op == "shuffle":
            n = arg.randint(0, 24)
            items = list(range(n))
            r.shuffle(items)
            draws.append({"op": op, "items": list(range(n)), "result": items})
        elif op == "uniform":
            a = arg.uniform(-50.0, 50.0)
            b = arg.uniform(-50.0, 50.0)
            draws.append({"op": op, "a": a, "b": b, "result": r.uniform(a, b)})
        elif op == "gauss":
            mu = arg.uniform(-10.0, 10.0)
            sigma = arg.uniform(0.1, 5.0)
            draws.append({"op": op, "mu": mu, "sigma": sigma, "result": r.gauss(mu, sigma)})
        elif op == "choices":
            mode = arg.choice(["equal", "weights", "cum"])
            n = arg.randint(1, 15)
            k = arg.randint(1, 6)
            pop = list(range(n))
            d = {"op": op, "mode": mode, "n": n, "k": k}
            if mode == "equal":
                res = r.choices(pop, k=k)
            elif mode == "weights":
                weights = [round(arg.uniform(0.0, 4.0), 3) for _ in range(n)]
                if sum(weights) <= 0.0:
                    weights[0] = 1.0
                d["weights"] = weights
                res = r.choices(pop, weights=weights, k=k)
            else:
                w = [round(arg.uniform(0.1, 4.0), 3) for _ in range(n)]
                it = iter(w)
                total = next(it)
                cum = [total]
                for x in it:
                    total = total + x
                    cum.append(total)
                d["cum_weights"] = cum
                res = r.choices(pop, cum_weights=cum, k=k)
            d["result"] = res
            draws.append(d)
        elif op == "sample":
            if arg.random() < 0.5:
                n = arg.randint(1, 80)
                k = arg.randint(0, n)
            else:
                n = arg.randint(30, 250)
                k = arg.randint(0, min(n, 12))
            draws.append({
                "op": op, "n": n, "k": k,
                "result": r.sample(range(n), k),
            })
    return draws


def build():
    cases = []
    for seed in INT_SEEDS:
        cases.append({"seed_kind": "int", "seed": seed, "draws": make_draws("int", seed)})
    for seed in STR_SEEDS:
        cases.append({"seed_kind": "str", "seed": seed, "draws": make_draws("str", seed)})
    return {
        "format": "mapyrandom-vectors-v1",
        "python": "3.12",
        "cases": cases,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    data = build()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    total = sum(len(c["draws"]) for c in data["cases"])
    print(f"wrote {out} ({len(data['cases'])} seeds, {total} draws)")


if __name__ == "__main__":
    main()
